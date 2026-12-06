"""Small helpers that turn raw job fields into analysis-ready features."""

import re

SENIORITY_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("intern", re.compile(r"\b(intern|internship|co-?op|student)\b", re.I)),
    ("lead", re.compile(r"\b(lead|principal|staff|architect|head of|director|manager|vp)\b", re.I)),
    ("senior", re.compile(r"\b(senior|sr\.?|iii|iv)\b", re.I)),
    ("entry", re.compile(r"\b(junior|jr\.?|entry[- ]level|new grad(uate)?|graduate|associate|i)\b", re.I)),
]

PROVINCES = {
    "AB": ["alberta", "calgary", "edmonton"],
    "BC": ["british columbia", "vancouver", "victoria", "burnaby", "surrey"],
    "ON": ["ontario", "toronto", "ottawa", "waterloo", "mississauga", "markham", "hamilton", "london, on"],
    "QC": ["quebec", "québec", "montreal", "montréal", "laval"],
    "MB": ["manitoba", "winnipeg"],
    "SK": ["saskatchewan", "saskatoon", "regina"],
    "NS": ["nova scotia", "halifax"],
    "NB": ["new brunswick", "fredericton", "moncton"],
    "NL": ["newfoundland", "st. john's"],
    "PE": ["prince edward island", "charlottetown"],
}
_PROVINCE_RES = {code: re.compile(rf"(?i:{'|'.join(words)})|\b{code}\b") for code, words in PROVINCES.items()}
_REMOTE_RE = re.compile(r"\b(remote|work from home|wfh|anywhere|distributed)\b", re.I)


def seniority_from_title(title: str) -> str:
    for label, pattern in SENIORITY_RULES:
        if pattern.search(title or ""):
            return label
    return "mid"


def province_from_location(location: str) -> str | None:
    for code, pattern in _PROVINCE_RES.items():
        if pattern.search(location or ""):
            return code
    return None


def looks_remote(*texts: str) -> bool:
    return any(_REMOTE_RE.search(t or "") for t in texts)


_MONEY_RE = re.compile(r"(\$|usd|cad|€|eur|£|gbp)?\s*(\d{1,3}(?:[,\s]\d{3})+|\d+(?:\.\d+)?)\s*(k)?", re.I)


def parse_salary(text: str | None) -> tuple[float | None, str | None]:
    """Parse free-text salary like '$120k - $150k', 'CAD 90,000/yr' or '$45/hour'.

    Returns (annual midpoint, currency) or (None, None) when nothing sensible is found.
    """
    if not text:
        return None, None
    lowered = text.lower()
    currency = None
    if "cad" in lowered or "c$" in lowered:
        currency = "CAD"
    elif "€" in text or "eur" in lowered:
        currency = "EUR"
    elif "£" in text or "gbp" in lowered:
        currency = "GBP"
    elif "$" in text or "usd" in lowered:
        currency = "USD"
    values = []
    for _, num, k in _MONEY_RE.findall(text):
        value = float(re.sub(r"[,\s]", "", num))
        if k:
            value *= 1000
        values.append(value)
    values = [v for v in values if v >= 10]
    if not values:
        return None, None
    mid = sum(values[:2]) / len(values[:2])
    if re.search(r"hour|/hr|hourly", lowered):
        mid *= 2080
    elif re.search(r"month", lowered):
        mid *= 12
    if not 15_000 <= mid <= 600_000:
        return None, None
    return round(mid, 2), currency or "USD"
