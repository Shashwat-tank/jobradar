"""Find which ATS a list of companies uses and how many Canadian tech roles each has.

Run with:  python -m app.pipeline.discover_boards slug1 slug2 ...
Used once to build companies.json; prints a JSON report.
"""

import json
import sys

import httpx

from .ats import FETCHERS, TECH_TITLE_RE
from .sources import TIMEOUT, USER_AGENT


def main(slugs: list[str]) -> None:
    report = []
    with httpx.Client(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as client:
        for slug in slugs:
            for ats, fetch in FETCHERS.items():
                try:
                    jobs = fetch(client, slug, slug)
                except Exception:  # noqa: BLE001
                    continue
                tech = [j for j in jobs if TECH_TITLE_RE.search(j.title)]
                report.append(
                    {
                        "ats": ats,
                        "slug": slug,
                        "canada": len(jobs),
                        "canada_tech": len(tech),
                        "salaried": sum(1 for j in tech if j.salary_min),
                        "sample": [j.title for j in tech[:3]],
                    }
                )
                print(f"{ats:10} {slug:22} canada={len(jobs):4} tech={len(tech):4}", flush=True)
    print("REPORT " + json.dumps(report))


if __name__ == "__main__":
    main(sys.argv[1:])
