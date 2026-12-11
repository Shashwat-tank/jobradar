"""Daily ETL: fetch -> clean -> enrich (skills, seniority, salary) -> load -> retrain.

Run with:  python -m app.pipeline.ingest
"""

import logging
from datetime import timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import IngestRun, Job, JobSkill, ModelArtifact, init_db, session_scope, utcnow
from ..ml import salary as salary_model
from ..ml.features import looks_remote, parse_salary, province_from_location, seniority_from_title
from ..ml.skills import clean_text, extract_skills
from .ats import load_companies
from .sources import RawJob, fetch_all

log = logging.getLogger("jobradar.ingest")

RETENTION_DAYS = 120


def normalize_salary(raw: RawJob) -> tuple[float | None, str | None]:
    if raw.salary_min or raw.salary_max:
        lo = raw.salary_min or raw.salary_max
        hi = raw.salary_max or raw.salary_min
        amount, currency = (float(lo) + float(hi)) / 2, (raw.salary_currency or "USD").upper()
    else:
        amount, currency = parse_salary(raw.salary_text)
    # Only CAD pay is kept: USD ranges on "Canada or US" listings are US pay bands and skew Canadian salaries upward.
    if amount is None or currency != "CAD":
        return None, None
    cad = amount
    if not 20_000 <= cad <= 500_000:
        return None, None
    return round(cad, 0), currency


def upsert_jobs(session: Session, raws: list[RawJob]) -> dict[str, int]:
    inserted = updated = skipped = 0
    seen: set[tuple[str, str]] = set()
    cutoff = utcnow() - timedelta(days=RETENTION_DAYS)
    # Cross-source dedupe on (normalized title, company, location).
    existing_keys = {
        (t.lower().strip(), c.lower().strip(), loc.lower().strip())
        for t, c, loc in session.execute(select(Job.title, Job.company, Job.location)).all()
    }
    for raw in raws:
        key = (raw.source, raw.external_id)
        if key in seen or not raw.title or raw.posted_at < cutoff:
            skipped += 1
            continue
        seen.add(key)
        job = session.scalar(select(Job).where(Job.source == raw.source, Job.external_id == raw.external_id))
        dedupe_key = (raw.title.lower().strip(), raw.company.lower().strip(), raw.location[:200].lower().strip())
        if job is None and dedupe_key in existing_keys:
            skipped += 1
            continue
        description = clean_text(raw.description)
        salary, currency = normalize_salary(raw)
        fields = dict(
            title=raw.title.strip()[:300],
            company=(raw.company or "Unknown").strip()[:200],
            location=raw.location[:200],
            province=province_from_location(raw.location),
            remote=raw.remote if raw.remote is not None else looks_remote(raw.location, raw.title),
            url=raw.url[:1000],
            description=description,
            category=raw.category,
            seniority=seniority_from_title(raw.title),
            salary_annual=salary,
            salary_currency=currency,
            posted_at=raw.posted_at,
            closed_at=None,  # listed again, so it's open
        )
        if job is None:
            job = Job(source=raw.source, external_id=raw.external_id, **fields)
            session.add(job)
            inserted += 1
            existing_keys.add(dedupe_key)
        else:
            for k, v in fields.items():
                setattr(job, k, v)
            job.skills.clear()
            updated += 1
        session.flush()
        for hit in extract_skills(f"{raw.title} {description}"):
            job.skills.append(JobSkill(skill=hit.name, category=hit.category))
    return {"inserted": inserted, "updated": updated, "skipped": skipped}


def fetched_scopes(source_stats: dict) -> list[tuple[str, str | None]]:
    """Which (source, company) listings were fetched in full this run. company=None means the whole source.

    Only these can tell us a job was closed: a board that errored or wasn't fetched says nothing.
    """
    scopes: list[tuple[str, str | None]] = []
    for name in ("remotive", "jobicy", "adzuna"):
        if isinstance(source_stats.get(name), int) and source_stats[name] > 0:
            scopes.append((name, None))
    boards = source_stats.get("boards") or {}
    for ats, companies in load_companies().items():
        for company in companies:
            if isinstance(boards.get(f"{ats}:{company['slug']}"), int):
                scopes.append((ats, company["name"]))
    return scopes


def close_missing(session: Session, raws: list[RawJob], scopes: list[tuple[str, str | None]]) -> int:
    """Mark jobs closed when their company's board (or feed) no longer lists them."""
    seen = {(r.source, r.external_id) for r in raws}
    now = utcnow()
    closed = 0
    for source, company in scopes:
        stmt = select(Job.id, Job.external_id).where(Job.source == source, Job.closed_at.is_(None))
        if company is not None:
            stmt = stmt.where(Job.company == company)
        gone = [jid for jid, ext in session.execute(stmt).all() if (source, ext) not in seen]
        if gone:
            session.execute(update(Job).where(Job.id.in_(gone)).values(closed_at=now))
            closed += len(gone)
    return closed


def prune(session: Session) -> int:
    cutoff = utcnow() - timedelta(days=RETENTION_DAYS)
    result = session.execute(delete(Job).where(Job.posted_at < cutoff))
    return result.rowcount or 0


def remove_demo(session: Session) -> int:
    """Generated demo postings make way as soon as real ones arrive."""
    removed = session.execute(delete(Job).where(Job.source == "demo")).rowcount or 0
    if removed:
        # Models trained on demo data shouldn't outlive it.
        session.execute(delete(ModelArtifact))
    return removed


def training_rows(session: Session) -> list[dict]:
    jobs = session.scalars(select(Job).where(Job.salary_annual.is_not(None))).all()
    return [
        {
            "title": j.title,
            "skills": [s.skill for s in j.skills],
            "seniority": j.seniority,
            "province": j.province,
            "remote": j.remote,
            "salary": j.salary_annual,
        }
        for j in jobs
    ]


def retrain(session: Session) -> dict:
    model = salary_model.train(training_rows(session))
    if model is None:
        return {"trained": False, "reason": f"need at least {salary_model.MIN_TRAINING_ROWS} salaried jobs"}
    session.add(ModelArtifact(name="salary", metrics=model.metrics, blob=model.dumps()))
    # Keep the five newest artifacts.
    old = session.scalars(
        select(ModelArtifact.id).where(ModelArtifact.name == "salary").order_by(ModelArtifact.created_at.desc()).offset(5)
    ).all()
    if old:
        session.execute(delete(ModelArtifact).where(ModelArtifact.id.in_(old)))
    return {"trained": True, **model.metrics}


def run(raws: list[RawJob] | None = None, source_stats: dict | None = None) -> dict:
    init_db()
    settings = get_settings()
    with session_scope() as session:
        run_row = IngestRun()
        session.add(run_row)
        session.commit()
        try:
            source_stats = source_stats or {}
            if raws is None:
                raws, source_stats = fetch_all(settings)
            stats = {"sources": source_stats, **upsert_jobs(session, raws)}
            stats["closed"] = close_missing(session, raws, fetched_scopes(source_stats))
            stats["pruned"] = prune(session)
            if any(r.source != "demo" for r in raws):
                stats["demo_removed"] = remove_demo(session)
            session.commit()
            stats["model"] = retrain(session)
            run_row.status = "ok"
            run_row.stats = stats
        except Exception as exc:
            session.rollback()
            run_row.status = "failed"
            run_row.stats = {"error": repr(exc)}
            raise
        finally:
            run_row.finished_at = utcnow()
            session.merge(run_row)
            session.commit()
    log.info("ingest finished: %s", stats)
    return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    print(run())
