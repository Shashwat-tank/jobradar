def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_empty_database(client):
    data = client.get("/api/overview").json()
    assert data["total_jobs"] == 0
    assert client.get("/api/model").json() == {"trained": False}
    assert client.post("/api/salary/predict", json={"title": "Developer"}).status_code == 503


def test_overview_and_skills(seeded):
    ov = seeded.get("/api/overview").json()
    assert ov["total_jobs"] > 100
    assert ov["sources"] == {"demo": ov["total_jobs"]}
    assert ov["last_ingest"]["status"] == "ok"

    top = seeded.get("/api/skills/top", params={"limit": 5}).json()
    assert len(top) == 5 and top[0]["jobs"] >= top[-1]["jobs"]

    ml = seeded.get("/api/skills/top", params={"category": "ml"}).json()
    assert all(s["category"] == "ml" for s in ml)

    trends = seeded.get("/api/skills/trends", params={"skills": "Python,LLMs", "weeks": 12}).json()
    assert len(trends["weeks"]) == len(trends["series"]["Python"]) > 0

    detail = seeded.get("/api/skills/detail/Python").json()
    assert detail["jobs"] > 0 and detail["related"]
    assert seeded.get("/api/skills/detail/COBOL").status_code == 404

    assert seeded.get("/api/salary/by-skill").json()
    assert seeded.get("/api/locations").json()[0]["jobs"] > 0


def test_jobs_listing_and_filters(seeded):
    page = seeded.get("/api/jobs", params={"page_size": 5}).json()
    assert len(page["items"]) == 5 and page["total"] > 5
    job_id = page["items"][0]["id"]
    assert seeded.get(f"/api/jobs/{job_id}").json()["description"]
    assert seeded.get("/api/jobs/999999").status_code == 404

    py = seeded.get("/api/jobs", params={"skill": "Python"}).json()
    assert all("Python" in j["skills"] for j in py["items"])
    entry = seeded.get("/api/jobs", params={"seniority": "entry"}).json()
    assert all(j["seniority"] == "entry" for j in entry["items"])


def test_match_and_upload(seeded):
    resume = "Computer science student. Projects in Python, pandas, scikit-learn and SQL. Built dashboards in Power BI."
    res = seeded.post("/api/match", json={"resume_text": resume, "top_k": 5}).json()
    assert len(res["matches"]) == 5
    assert "Python" in res["resume_skills"]
    assert res["matches"][0]["score"] >= res["matches"][-1]["score"]

    up = seeded.post("/api/match/upload", files={"file": ("resume.txt", resume.encode(), "text/plain")})
    assert up.status_code == 200 and up.json()["matches"]
    short = seeded.post("/api/match/upload", files={"file": ("r.txt", b"hi", "text/plain")})
    assert short.status_code == 400
    assert seeded.post("/api/match", json={"resume_text": "too short"}).status_code == 422


def test_salary_model_endpoints(seeded):
    info = seeded.get("/api/model").json()
    assert info["trained"] and info["metrics"]["mae"] > 0
    pred = seeded.post(
        "/api/salary/predict",
        json={"title": "Machine Learning Engineer", "skills": ["Python", "PyTorch"], "seniority": "mid", "province": "ON"},
    ).json()
    assert 30_000 < pred["predicted_salary"] < 400_000


def test_ingest_is_idempotent(seeded):
    from app.pipeline.demo import generate
    from app.pipeline.ingest import run

    before = seeded.get("/api/overview").json()["total_jobs"]
    stats = run(generate(n=300))
    assert stats["inserted"] == 0
    assert seeded.get("/api/overview").json()["total_jobs"] == before


def test_real_data_replaces_demo(seeded):
    from datetime import UTC, datetime

    from app.pipeline.ingest import run
    from app.pipeline.sources import RawJob

    real = RawJob(
        source="remotive",
        external_id="1",
        title="Junior Python Developer",
        company="Real Co",
        location="Remote (Canada)",
        url="https://example.com/job/1",
        description="Python, Django and PostgreSQL.",
        posted_at=datetime.now(UTC).replace(tzinfo=None),
        remote=True,
    )
    stats = run([real])
    assert stats["demo_removed"] > 0
    ov = seeded.get("/api/overview").json()
    assert ov["sources"] == {"remotive": 1}
    job = seeded.get("/api/jobs").json()["items"][0]
    assert set(job["skills"]) >= {"Python", "Django", "PostgreSQL"}


def test_database_url_quotes_are_stripped(monkeypatch):
    from app.config import Settings

    s = Settings(database_url='"postgresql://u:p@host/db?sslmode=require"')
    assert s.sqlalchemy_url == "postgresql+psycopg://u:p@host/db?sslmode=require"


def test_jobs_closed_on_the_board_are_hidden(client):
    from datetime import UTC, datetime

    from app.pipeline.ingest import run
    from app.pipeline.sources import RawJob

    now = datetime.now(UTC).replace(tzinfo=None)

    def job(source, ext, company, title):
        return RawJob(
            source=source,
            external_id=ext,
            title=title,
            company=company,
            location="Toronto, ON",
            url=f"https://example.com/{ext}",
            description="Python and AWS.",
            posted_at=now,
        )

    a = job("greenhouse", "a", "Faire", "Backend Engineer")
    b = job("greenhouse", "b", "Faire", "Data Engineer")
    w = job("lever", "w", "Wave", "Frontend Engineer")
    run([a, b, w], {"boards": {"greenhouse:faire": 2, "lever:waveapps": 1}})
    assert client.get("/api/overview").json()["total_jobs"] == 3

    # Faire closed "b"; Wave's board failed this time, so its job must stay open.
    stats = run([a], {"boards": {"greenhouse:faire": 1, "lever:waveapps": "error: ConnectError"}})
    assert stats["closed"] == 1
    titles = {j["title"] for j in client.get("/api/jobs").json()["items"]}
    assert titles == {"Backend Engineer", "Frontend Engineer"}
    assert client.get("/api/overview").json()["total_jobs"] == 2
    assert (
        client.post("/api/match", json={"resume_text": "Data engineer with Python and AWS experience " * 3}).json()[
            "jobs_considered"
        ]
        == 2
    )

    # It comes back if the company re-posts it.
    run([a, b], {"boards": {"greenhouse:faire": 2}})
    assert client.get("/api/overview").json()["total_jobs"] == 3
