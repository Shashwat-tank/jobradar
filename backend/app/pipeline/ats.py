"""Company career boards: real postings straight from employers.

Many companies publish their open roles through the free, official job board
APIs of their applicant tracking system (Greenhouse, Lever, Ashby). We read
those boards for a curated list of companies and keep the roles based in
Canada (or remote within Canada).
"""

import html
import json
import logging
import re
from datetime import UTC, datetime
from pathlib import Path

import httpx

from .sources import RawJob

log = logging.getLogger(__name__)
COMPANIES_FILE = Path(__file__).with_name("companies.json")

CANADA_RE = re.compile(
    r"\bcanada\b|\bcanadian\b|toronto|vancouver|montr[eé]al|calgary|ottawa|edmonton|waterloo|kitchener|winnipeg|halifax|"
    r"victoria, bc|qu[eé]bec|mississauga|burnaby|markham|saskatoon|regina|fredericton|"
    r",\s*(?:AB|BC|ON|QC|MB|SK|NS|NB|NL|PE)\b",
    re.I,
)
# "$120,000 - $150,000 CAD" or "CA$120,000—CA$150,000"
CAD_RANGE_RE = re.compile(
    r"(?:CA)?\$\s?(\d{2,3}(?:,\d{3})+|\d{2,3}k)\s*(?:-|–|—|to)\s*(?:CA)?\$?\s?(\d{2,3}(?:,\d{3})+|\d{2,3}k)\s*(?:CAD|CA\$)?",
    re.I,
)


def is_canada(*locations: str | None) -> bool:
    return any(loc and CANADA_RE.search(loc) for loc in locations)


def _money(s: str) -> float:
    s = s.lower().replace(",", "")
    return float(s[:-1]) * 1000 if s.endswith("k") else float(s)


def cad_range_from_text(text: str) -> tuple[float | None, float | None]:
    """Find a CAD pay range in a posting (Canadian pay transparency sections)."""
    if "CAD" not in text and "CA$" not in text:
        return None, None
    for m in CAD_RANGE_RE.finditer(text):
        lo, hi = _money(m.group(1)), _money(m.group(2))
        if 20_000 <= lo <= hi <= 600_000:
            return lo, hi
    return None, None


def _ms(ts: int | None) -> datetime:
    if not ts:
        return datetime.now(UTC).replace(tzinfo=None)
    return datetime.fromtimestamp(ts / 1000, UTC).replace(tzinfo=None)


def _iso(value: str | None) -> datetime:
    if not value:
        return datetime.now(UTC).replace(tzinfo=None)
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt.astimezone(UTC).replace(tzinfo=None) if dt.tzinfo else dt


# ---------- Greenhouse ----------


def parse_greenhouse(data: dict, slug: str, name: str) -> list[RawJob]:
    out = []
    for item in data.get("jobs", []):
        location = (item.get("location") or {}).get("name", "")
        offices = [o.get("location") or o.get("name") for o in item.get("offices") or []]
        if not is_canada(location, *offices):
            continue
        content = html.unescape(item.get("content") or "")
        lo, hi = cad_range_from_text(content)
        out.append(
            RawJob(
                source="greenhouse",
                external_id=f"{slug}:{item['id']}",
                title=item.get("title", ""),
                company=name,
                location=location,
                url=item.get("absolute_url", ""),
                description=content,
                posted_at=_iso(item.get("first_published") or item.get("updated_at")),
                category=((item.get("departments") or [{}])[0] or {}).get("name"),
                salary_min=lo,
                salary_max=hi,
                salary_currency="CAD" if lo else None,
                remote=bool(re.search(r"remote", location, re.I)),
            )
        )
    return out


def fetch_greenhouse(client: httpx.Client, slug: str, name: str) -> list[RawJob]:
    resp = client.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", params={"content": "true"})
    resp.raise_for_status()
    return parse_greenhouse(resp.json(), slug, name)


# ---------- Lever ----------


def parse_lever(data: list, slug: str, name: str) -> list[RawJob]:
    out = []
    for item in data:
        cats = item.get("categories") or {}
        locations = [cats.get("location")] + list(cats.get("allLocations") or [])
        if not (is_canada(*locations) or (item.get("country") or "").upper() == "CA"):
            continue
        sections = " ".join(f"{s.get('text', '')} {s.get('content', '')}" for s in item.get("lists") or [])
        description = f"{item.get('description', '')} {sections} {item.get('additional', '')}"
        salary = item.get("salaryRange") or {}
        lo = hi = None
        currency = None
        if salary.get("min") and (salary.get("interval") or "").startswith("per-year"):
            lo, hi, currency = salary.get("min"), salary.get("max"), salary.get("currency")
        else:
            lo, hi = cad_range_from_text(html.unescape(description))
            currency = "CAD" if lo else None
        out.append(
            RawJob(
                source="lever",
                external_id=f"{slug}:{item['id']}",
                title=item.get("text", ""),
                company=name,
                location=cats.get("location") or "Canada",
                url=item.get("hostedUrl", ""),
                description=description,
                posted_at=_ms(item.get("createdAt")),
                category=cats.get("team"),
                salary_min=lo,
                salary_max=hi,
                salary_currency=currency,
                remote=(item.get("workplaceType") == "remote") or bool(re.search(r"remote", cats.get("location") or "", re.I)),
            )
        )
    return out


def fetch_lever(client: httpx.Client, slug: str, name: str) -> list[RawJob]:
    resp = client.get(f"https://api.lever.co/v0/postings/{slug}", params={"mode": "json"})
    resp.raise_for_status()
    return parse_lever(resp.json(), slug, name)


# ---------- Ashby ----------


def parse_ashby(data: dict, slug: str, name: str) -> list[RawJob]:
    out = []
    for item in data.get("jobs", []):
        if item.get("isListed") is False:
            continue
        locations = [item.get("location")] + [s.get("location") for s in item.get("secondaryLocations") or []]
        country = ((item.get("address") or {}).get("postalAddress") or {}).get("addressCountry") or ""
        if not (is_canada(*locations, country)):
            continue
        lo = hi = None
        currency = None
        for comp in (item.get("compensation") or {}).get("summaryComponents") or []:
            if comp.get("compensationType") == "Salary" and comp.get("interval") == "1 YEAR" and comp.get("minValue"):
                lo, hi, currency = comp.get("minValue"), comp.get("maxValue"), comp.get("currencyCode")
                break
        out.append(
            RawJob(
                source="ashby",
                external_id=f"{slug}:{item['id']}",
                title=item.get("title", ""),
                company=name,
                location=item.get("location") or "Canada",
                url=item.get("jobUrl", ""),
                description=item.get("descriptionHtml") or item.get("descriptionPlain") or "",
                posted_at=_iso(item.get("publishedAt")),
                category=item.get("department"),
                salary_min=lo,
                salary_max=hi,
                salary_currency=currency,
                remote=bool(item.get("isRemote")),
            )
        )
    return out


def fetch_ashby(client: httpx.Client, slug: str, name: str) -> list[RawJob]:
    resp = client.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}", params={"includeCompensation": "true"})
    resp.raise_for_status()
    return parse_ashby(resp.json(), slug, name)


FETCHERS = {"greenhouse": fetch_greenhouse, "lever": fetch_lever, "ashby": fetch_ashby}

# Roles we analyse: tech and data. Sales, legal, HR etc. are skipped.
TECH_TITLE_RE = re.compile(
    r"engineer|developer|software|data|machine learning|\bml\b|\bai\b|devops|\bsre\b|reliability|cloud|platform|"
    r"backend|back-end|frontend|front-end|full[- ]?stack|mobile|ios|android|security|analyst|scientist|architect|"
    r"infrastructure|\bqa\b|quality|test|programmer|technical|systems|database|analytics|product designer",
    re.I,
)


def load_companies() -> dict[str, list[dict]]:
    return json.loads(COMPANIES_FILE.read_text())


def fetch_companies(client: httpx.Client) -> tuple[list[RawJob], dict[str, int | str]]:
    jobs: list[RawJob] = []
    stats: dict[str, int | str] = {}
    for ats, companies in load_companies().items():
        for company in companies:
            key = f"{ats}:{company['slug']}"
            try:
                found = [j for j in FETCHERS[ats](client, company["slug"], company["name"]) if TECH_TITLE_RE.search(j.title)]
                jobs.extend(found)
                stats[key] = len(found)
            except Exception as exc:  # noqa: BLE001 - one bad board shouldn't stop the run
                log.warning("board %s failed: %s", key, exc)
                stats[key] = f"error: {type(exc).__name__}"
    return jobs, stats
