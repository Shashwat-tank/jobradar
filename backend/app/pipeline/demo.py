"""Synthetic demo postings for local development and tests.

These are generated, not real jobs: every one has source="demo" and the UI
shows a banner while demo data is present. Production data comes from the
daily pipeline (app.pipeline.ingest).

Run with:  python -m app.pipeline.demo
"""

import random
from datetime import UTC, datetime, timedelta

from .sources import RawJob

ROLES = {
    "Software Developer": (
        ["Python", "Java", "JavaScript", "SQL", "Git", "REST APIs", "Docker", "AWS", "Agile", "Testing"],
        85_000,
    ),
    "Full Stack Developer": (
        ["TypeScript", "React", "Node.js", "PostgreSQL", "Docker", "Git", "REST APIs", "Next.js", "AWS", "Testing"],
        90_000,
    ),
    "Frontend Developer": (["JavaScript", "TypeScript", "React", "HTML/CSS", "Tailwind", "Next.js", "Testing", "Git"], 82_000),
    "Backend Engineer": (
        ["Python", "Go", "PostgreSQL", "Redis", "Kubernetes", "Microservices", "AWS", "gRPC", "System Design"],
        105_000,
    ),
    "Data Analyst": (["SQL", "Excel", "Power BI", "Tableau", "Python", "Statistics", "Data Visualization", "Pandas"], 70_000),
    "Data Scientist": (
        ["Python", "Machine Learning", "scikit-learn", "SQL", "Statistics", "Pandas", "XGBoost", "Deep Learning"],
        100_000,
    ),
    "Machine Learning Engineer": (
        ["Python", "PyTorch", "MLOps", "Docker", "Kubernetes", "AWS", "LLMs", "Machine Learning", "RAG"],
        125_000,
    ),
    "Data Engineer": (["Python", "SQL", "Spark", "Airflow", "dbt", "Snowflake", "Kafka", "ETL", "AWS"], 110_000),
    "DevOps Engineer": (
        ["Kubernetes", "Terraform", "AWS", "CI/CD", "Linux", "Docker", "Prometheus", "Bash", "GitHub Actions"],
        110_000,
    ),
    "Cloud Engineer": (["Azure", "AWS", "Terraform", "Kubernetes", "Python", "Linux", "Security", "Serverless"], 108_000),
}
LEVELS = [
    ("Junior ", 0.8, 3),
    ("", 1.0, 4),
    ("Senior ", 1.3, 3),
    ("Intern - ", 0.5, 1),
    ("New Grad ", 0.78, 2),
    ("Lead ", 1.5, 1),
]
CITIES = [
    ("Calgary, AB", 1.0),
    ("Toronto, ON", 1.07),
    ("Vancouver, BC", 1.08),
    ("Montreal, QC", 0.95),
    ("Ottawa, ON", 1.0),
    ("Edmonton, AB", 0.97),
    ("Waterloo, ON", 1.02),
    ("Remote (Canada)", 1.03),
]
COMPANIES = [
    "Northwind Labs",
    "Maple Analytics",
    "Prairie Cloud",
    "Aurora Systems",
    "Chinook Data",
    "Bow River Tech",
    "Lakeshore AI",
    "Granite Software",
    "Polar Bytes",
    "Foothills Digital",
    "Cedar Robotics",
    "Harbour Fintech",
]


def generate(n: int = 600, seed: int = 7, days: int = 90) -> list[RawJob]:
    rng = random.Random(seed)
    now = datetime.now(UTC).replace(tzinfo=None)
    jobs = []
    for i in range(n):
        role, (pool, base) = rng.choice(list(ROLES.items()))
        prefix, mult, _ = rng.choices(LEVELS, weights=[w for *_, w in LEVELS])[0]
        city, city_mult = rng.choice(CITIES)
        skills = rng.sample(pool, k=rng.randint(4, min(8, len(pool))))
        # Trend: LLM/RAG demand rises over the window so the trends chart has a story.
        age = rng.random() * days
        if age < days / 2 and rng.random() < 0.35:
            skills.append(rng.choice(["LLMs", "RAG"]))
        has_salary = rng.random() < 0.6
        salary = base * mult * city_mult * (1 + 0.04 * len(skills)) * rng.uniform(0.88, 1.12)
        desc = (
            f"<p>{rng.choice(COMPANIES)} is hiring a {prefix}{role}. You will build and ship features with "
            f"{', '.join(skills[:-1])} and {skills[-1]}. We value clear communication and ownership.</p>"
        )
        jobs.append(
            RawJob(
                source="demo",
                external_id=f"demo-{i}",
                title=f"{prefix}{role}",
                company=rng.choice(COMPANIES),
                location=city,
                url="",
                description=desc,
                posted_at=now - timedelta(days=age),
                category=role,
                salary_min=round(salary * 0.92, -3) if has_salary else None,
                salary_max=round(salary * 1.08, -3) if has_salary else None,
                salary_currency="CAD" if has_salary else None,
                remote=city.startswith("Remote"),
            )
        )
    return jobs


if __name__ == "__main__":
    from .ingest import run

    print(run(generate()))
