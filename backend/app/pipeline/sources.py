"""Job sources. Each returns a list of RawJob dicts in a common shape.

- Company career boards (see ats.py) are the main source: real postings from 45+ employers.

- Remotive and Jobicy are free and keyless (remote tech jobs open to Canada).
- Adzuna is free with a sign-up and has Canadian on-site jobs with salaries.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx

from ..config import Settings

log = logging.getLogger(__name__)
USER_AGENT = "JobRadar/1.0 (portfolio project; job market analytics)"
TIMEOUT = httpx.Timeout(30.0)


@dataclass
class RawJob:
    source: str
    external_id: str
    title: str
    company: str
    location: str
    url: str
    description: str
    posted_at: datetime
    category: str | None = None
    salary_text: str | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    remote: bool | None = None


def _parse_date(value: str | None) -> datetime:
    if not value:
        return datetime.now(UTC).replace(tzinfo=None)
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = datetime.strptime(value[:19], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return datetime.now(UTC).replace(tzinfo=None)
    if dt.tzinfo:
        dt = dt.astimezone(UTC).replace(tzinfo=None)
    return dt


CANADA_OK = ("canada", "worldwide", "anywhere", "north america", "americas", "global")


def fetch_remotive(client: httpx.Client) -> list[RawJob]:
    jobs = []
    for categ in ("software-dev", "data", "devops"):
        resp = client.get("https://remotive.com/api/remote-jobs", params={"category": categ})
        resp.raise_for_status()
        for item in resp.json().get("jobs", []):
            loc = item.get("candidate_required_location") or ""
            if loc and not any(k in loc.lower() for k in CANADA_OK):
                continue
            jobs.append(
                RawJob(
                    source="remotive",
                    external_id=str(item["id"]),
                    title=item.get("title", ""),
                    company=item.get("company_name", ""),
                    location=f"Remote ({loc})" if loc else "Remote",
                    url=item.get("url", ""),
                    description=item.get("description", ""),
                    posted_at=_parse_date(item.get("publication_date")),
                    category=item.get("category"),
                    salary_text=item.get("salary") or None,
                    remote=True,
                )
            )
    return jobs


def fetch_jobicy(client: httpx.Client) -> list[RawJob]:
    resp = client.get("https://jobicy.com/api/v2/remote-jobs", params={"count": 100, "geo": "canada"})
    resp.raise_for_status()
    jobs = []
    for item in resp.json().get("jobs", []):
        industry = item.get("jobIndustry") or []
        jobs.append(
            RawJob(
                source="jobicy",
                external_id=str(item["id"]),
                title=item.get("jobTitle", ""),
                company=item.get("companyName", ""),
                location=f"Remote ({item.get('jobGeo', 'Canada')})",
                url=item.get("url", ""),
                description=item.get("jobDescription", "") or item.get("jobExcerpt", ""),
                posted_at=_parse_date(item.get("pubDate")),
                category=industry[0] if industry else None,
                salary_min=item.get("annualSalaryMin"),
                salary_max=item.get("annualSalaryMax"),
                salary_currency=item.get("salaryCurrency"),
                remote=True,
            )
        )
    return jobs


def fetch_adzuna(client: httpx.Client, settings: Settings) -> list[RawJob]:
    if not (settings.adzuna_app_id and settings.adzuna_app_key):
        log.info("Adzuna keys not set; skipping Adzuna")
        return []
    jobs = []
    for query in [q.strip() for q in settings.adzuna_queries.split(",") if q.strip()]:
        for page in range(1, settings.adzuna_pages + 1):
            resp = client.get(
                f"https://api.adzuna.com/v1/api/jobs/ca/search/{page}",
                params={
                    "app_id": settings.adzuna_app_id,
                    "app_key": settings.adzuna_app_key,
                    "what": query,
                    "results_per_page": 50,
                    "max_days_old": 30,
                    "content-type": "application/json",
                },
            )
            resp.raise_for_status()
            results = resp.json().get("results", [])
            for item in results:
                jobs.append(
                    RawJob(
                        source="adzuna",
                        external_id=str(item["id"]),
                        title=item.get("title", ""),
                        company=(item.get("company") or {}).get("display_name", ""),
                        location=(item.get("location") or {}).get("display_name", "Canada"),
                        url=item.get("redirect_url", ""),
                        description=item.get("description", ""),
                        posted_at=_parse_date(item.get("created")),
                        category=(item.get("category") or {}).get("label"),
                        salary_min=item.get("salary_min"),
                        salary_max=item.get("salary_max"),
                        salary_currency="CAD" if item.get("salary_min") else None,
                    )
                )
            if len(results) < 50:
                break
    return jobs


def fetch_all(settings: Settings) -> tuple[list[RawJob], dict[str, int | str]]:
    """Fetch every source; a failing source is logged and skipped, not fatal."""
    stats: dict[str, int | str] = {}
    out: list[RawJob] = []
    with httpx.Client(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as client:
        for name, fn in (
            ("remotive", lambda: fetch_remotive(client)),
            ("jobicy", lambda: fetch_jobicy(client)),
            ("adzuna", lambda: fetch_adzuna(client, settings)),
        ):
            try:
                jobs = fn()
                stats[name] = len(jobs)
                out.extend(jobs)
            except Exception as exc:  # noqa: BLE001 - one bad source shouldn't stop the run
                log.exception("source %s failed", name)
                stats[name] = f"error: {type(exc).__name__}"
        # Real postings straight from company career boards (Greenhouse, Lever, Ashby).
        from .ats import fetch_companies

        company_jobs, board_stats = fetch_companies(client)
        out.extend(company_jobs)
        stats["company_boards"] = len(company_jobs)
        stats["boards"] = board_stats
    return out, stats
