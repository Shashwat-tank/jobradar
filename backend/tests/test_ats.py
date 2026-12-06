from app.pipeline.ats import cad_range_from_text, is_canada, parse_ashby, parse_greenhouse, parse_lever


def test_is_canada():
    assert is_canada("Toronto, Ontario")
    assert is_canada("Remote - Canada")
    assert is_canada("Calgary, AB")
    assert not is_canada("San Francisco, CA")
    assert not is_canada("Remote - US", None)


def test_cad_range():
    assert cad_range_from_text("The base pay range is $120,000 - $150,000 CAD.") == (120000, 150000)
    assert cad_range_from_text("CA$95,000—CA$110,000 per year") == (95000, 110000)
    assert cad_range_from_text("$120,000 - $150,000 USD") == (None, None)


def test_parse_greenhouse_filters_to_canada():
    data = {
        "jobs": [
            {
                "id": 1,
                "title": "Software Engineer",
                "location": {"name": "Toronto, ON"},
                "absolute_url": "https://x/1",
                "updated_at": "2026-12-01T10:00:00-05:00",
                "content": "&lt;p&gt;Python and AWS. $100,000 - $130,000 CAD&lt;/p&gt;",
            },
            {
                "id": 2,
                "title": "Software Engineer",
                "location": {"name": "New York, NY"},
                "absolute_url": "https://x/2",
                "updated_at": "2026-12-01T10:00:00-05:00",
                "content": "",
            },
        ]
    }
    jobs = parse_greenhouse(data, "acme", "Acme")
    assert len(jobs) == 1
    assert jobs[0].external_id == "acme:1" and jobs[0].company == "Acme"
    assert (jobs[0].salary_min, jobs[0].salary_max, jobs[0].salary_currency) == (100000, 130000, "CAD")
    assert "<p>" in jobs[0].description


def test_parse_lever_uses_salary_range():
    data = [
        {
            "id": "a",
            "text": "Data Analyst",
            "categories": {"location": "Vancouver, BC", "team": "Data"},
            "hostedUrl": "https://x/a",
            "createdAt": 1764950400000,
            "description": "SQL and Tableau",
            "lists": [],
            "workplaceType": "hybrid",
            "salaryRange": {"min": 80000, "max": 95000, "currency": "CAD", "interval": "per-year-salary"},
        },
        {
            "id": "b",
            "text": "Data Analyst",
            "categories": {"location": "London, UK"},
            "hostedUrl": "https://x/b",
            "createdAt": 1764950400000,
        },
    ]
    jobs = parse_lever(data, "acme", "Acme")
    assert len(jobs) == 1 and jobs[0].salary_min == 80000 and jobs[0].category == "Data"


def test_parse_ashby_compensation_and_country():
    data = {
        "jobs": [
            {
                "id": "x",
                "title": "ML Engineer",
                "location": "Remote",
                "isRemote": True,
                "jobUrl": "https://x/x",
                "publishedAt": "2026-12-02T00:00:00Z",
                "descriptionHtml": "<p>PyTorch</p>",
                "address": {"postalAddress": {"addressCountry": "Canada"}},
                "compensation": {
                    "summaryComponents": [
                        {
                            "compensationType": "Salary",
                            "interval": "1 YEAR",
                            "currencyCode": "CAD",
                            "minValue": 140000,
                            "maxValue": 170000,
                        }
                    ]
                },
            },
            {
                "id": "y",
                "title": "ML Engineer",
                "location": "Berlin",
                "jobUrl": "https://x/y",
                "publishedAt": "2026-12-02T00:00:00Z",
            },
        ]
    }
    jobs = parse_ashby(data, "acme", "Acme")
    assert len(jobs) == 1 and jobs[0].remote and jobs[0].salary_max == 170000
