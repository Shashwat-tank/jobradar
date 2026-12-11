"""Analytics queries behind the dashboard.

Simple counts run as SQL aggregates; anything needing percentiles, weekly
bucketing or co-occurrence is done in pandas on a filtered frame, which keeps
it portable between SQLite (dev/tests) and Postgres (prod).
"""

from datetime import timedelta

import pandas as pd
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from .db import IngestRun, Job, JobSkill, utcnow


def _since(days: int | None):
    return utcnow() - timedelta(days=days) if days else None


def _job_filter(stmt: Select, days: int | None = None, seniority: str | None = None, open_only: bool = True) -> Select:
    if open_only:
        stmt = stmt.where(Job.closed_at.is_(None))
    if since := _since(days):
        stmt = stmt.where(Job.posted_at >= since)
    if seniority:
        stmt = stmt.where(Job.seniority == seniority)
    return stmt


def overview(session: Session, days: int | None = None) -> dict:
    total = session.scalar(_job_filter(select(func.count(Job.id)), days)) or 0
    companies = session.scalar(_job_filter(select(func.count(func.distinct(Job.company))), days)) or 0
    new_7d = session.scalar(_job_filter(select(func.count(Job.id)).where(Job.posted_at >= utcnow() - timedelta(days=7)))) or 0
    remote = session.scalar(_job_filter(select(func.count(Job.id)).where(Job.remote.is_(True)), days)) or 0
    entry = session.scalar(_job_filter(select(func.count(Job.id)).where(Job.seniority.in_(["entry", "intern"])), days)) or 0
    salaries = pd.Series(
        session.scalars(_job_filter(select(Job.salary_annual).where(Job.salary_annual.is_not(None)), days)).all(),
        dtype=float,
    )
    sources = dict(session.execute(_job_filter(select(Job.source, func.count(Job.id)), days).group_by(Job.source)).all())
    last = session.scalar(select(IngestRun).order_by(IngestRun.started_at.desc()).limit(1))
    return {
        "total_jobs": total,
        "companies": companies,
        "new_last_7_days": new_7d,
        "remote_share": round(remote / total, 3) if total else 0,
        "entry_level_share": round(entry / total, 3) if total else 0,
        "median_salary": float(salaries.median()) if len(salaries) else None,
        "salaried_jobs": int(len(salaries)),
        "sources": sources,
        "last_ingest": {"at": last.finished_at or last.started_at, "status": last.status} if last else None,
    }


def top_skills(session: Session, days=None, category=None, seniority=None, limit=20) -> list[dict]:
    total = session.scalar(_job_filter(select(func.count(Job.id)), days, seniority)) or 0
    stmt = _job_filter(
        select(JobSkill.skill, JobSkill.category, func.count(JobSkill.job_id).label("jobs")).join(Job),
        days,
        seniority,
    )
    if category:
        stmt = stmt.where(JobSkill.category == category)
    rows = session.execute(
        stmt.group_by(JobSkill.skill, JobSkill.category).order_by(func.count(JobSkill.job_id).desc()).limit(limit)
    ).all()
    return [{"skill": s, "category": c, "jobs": n, "share": round(n / total, 3) if total else 0} for s, c, n in rows]


def _skill_frame(session: Session, days=None, seniority=None, open_only: bool = True) -> pd.DataFrame:
    stmt = _job_filter(
        select(Job.id.label("job_id"), Job.posted_at, Job.seniority, Job.salary_annual, JobSkill.skill, JobSkill.category).join(
            JobSkill, JobSkill.job_id == Job.id
        ),
        days,
        seniority,
        open_only,
    )
    return pd.DataFrame(session.execute(stmt).all(), columns=["job_id", "posted_at", "seniority", "salary", "skill", "category"])


def skill_trends(session: Session, skills: list[str], weeks: int = 12) -> dict:
    since = utcnow() - timedelta(weeks=weeks)
    jobs = pd.DataFrame(
        session.execute(select(Job.id, Job.posted_at).where(Job.posted_at >= since)).all(), columns=["job_id", "posted_at"]
    )
    if jobs.empty:
        return {"weeks": [], "series": {s: [] for s in skills}}
    jobs["week"] = pd.to_datetime(jobs["posted_at"]).dt.to_period("W-SUN").dt.start_time
    per_week = jobs.groupby("week")["job_id"].nunique()
    # A partial week at the edge of the window has too few postings to give a stable share.
    per_week = per_week[per_week >= max(3, int(per_week.median() * 0.25))]
    df = _skill_frame(session, days=weeks * 7, open_only=False)
    df = df[df["skill"].isin(skills)]
    df["week"] = pd.to_datetime(df["posted_at"]).dt.to_period("W-SUN").dt.start_time
    counts = df.groupby(["week", "skill"])["job_id"].nunique().unstack(fill_value=0).reindex(per_week.index, fill_value=0)
    share = counts.div(per_week, axis=0).fillna(0).round(4)
    return {
        "weeks": [w.date().isoformat() for w in per_week.index],
        "jobs_per_week": per_week.astype(int).tolist(),
        "series": {s: (share[s].tolist() if s in share else [0.0] * len(per_week)) for s in skills},
    }


def salary_by_skill(session: Session, days=None, min_jobs: int = 5, limit: int = 20) -> list[dict]:
    # Pay uses every posting from the window, closed ones included, for a steadier median.
    df = _skill_frame(session, days, open_only=False).dropna(subset=["salary"])
    if df.empty:
        return []
    g = df.groupby(["skill", "category"])["salary"]
    out = pd.DataFrame({"jobs": g.size(), "median": g.median(), "p25": g.quantile(0.25), "p75": g.quantile(0.75)}).reset_index()
    out = out[out["jobs"] >= min_jobs].sort_values("median", ascending=False).head(limit)
    return [
        {
            "skill": r.skill,
            "category": r.category,
            "jobs": int(r.jobs),
            "median": round(r.median),
            "p25": round(r.p25),
            "p75": round(r.p75),
        }
        for r in out.itertuples()
    ]


def skill_detail(session: Session, skill: str, days=None) -> dict | None:
    df = _skill_frame(session, days)
    if df.empty or skill not in set(df["skill"]):
        return None
    total_jobs = df["job_id"].nunique()
    with_skill = set(df.loc[df["skill"] == skill, "job_id"])
    sub = df[df["job_id"].isin(with_skill)]
    # Lift = P(other | skill) / P(other): >1 means the pair shows up together more than chance.
    base = df.groupby("skill")["job_id"].nunique() / total_jobs
    cond = sub[sub["skill"] != skill].groupby("skill")["job_id"].nunique()
    related = (
        pd.DataFrame({"jobs": cond, "lift": (cond / len(with_skill)) / base.reindex(cond.index)})
        .query("jobs >= 2")
        .sort_values(["lift", "jobs"], ascending=False)
        .head(10)
    )
    salaries = sub.drop_duplicates("job_id")["salary"].dropna()
    seniority = sub.drop_duplicates("job_id")["seniority"].value_counts().to_dict()
    return {
        "skill": skill,
        "category": df.loc[df["skill"] == skill, "category"].iloc[0],
        "jobs": len(with_skill),
        "share": round(len(with_skill) / total_jobs, 3),
        "median_salary": round(float(salaries.median())) if len(salaries) else None,
        "seniority": seniority,
        "related": [{"skill": s, "jobs": int(r.jobs), "lift": round(float(r.lift), 2)} for s, r in related.iterrows()],
    }


def locations(session: Session, days=None) -> list[dict]:
    rows = session.execute(
        _job_filter(select(Job.province, Job.remote, func.count(Job.id)), days).group_by(Job.province, Job.remote)
    ).all()
    counts: dict[str, int] = {}
    for prov, remote, n in rows:
        key = prov or ("Remote" if remote else "Canada (city not listed)")
        counts[key] = counts.get(key, 0) + n
    return [{"location": k, "jobs": v} for k, v in sorted(counts.items(), key=lambda kv: -kv[1])]
