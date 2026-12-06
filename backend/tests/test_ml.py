from app.ml.matcher import JobDoc, match_resume, skill_gaps
from app.ml.salary import train
from app.ml.skills import extract_skills
from app.pipeline.demo import generate


def test_matcher_ranks_relevant_job_first():
    jobs = [
        JobDoc(
            1,
            "Data Scientist",
            "A",
            "Python machine learning scikit-learn statistics pandas",
            ["Python", "Machine Learning", "scikit-learn", "Statistics", "Pandas"],
        ),
        JobDoc(
            2, "Frontend Developer", "B", "React TypeScript HTML CSS Tailwind", ["React", "TypeScript", "HTML/CSS", "Tailwind"]
        ),
        JobDoc(3, "DevOps Engineer", "C", "Kubernetes Terraform AWS Linux", ["Kubernetes", "Terraform", "AWS", "Linux"]),
    ]
    resume = "Built ML models in Python with scikit-learn and pandas; studied statistics at university."
    skills, results = match_resume(resume, jobs)
    assert results[0].job_id == 1
    assert "Python" in skills
    assert results[0].skill_coverage == 1.0
    assert results[-1].score < results[0].score
    gaps = skill_gaps(results)
    assert all("Python" != g["skill"] for g in gaps)


def test_matcher_handles_no_jobs():
    skills, results = match_resume("Python developer with React experience and more text", [])
    assert results == [] and "Python" in skills


def test_salary_model_beats_baseline():
    rows = []
    for raw in generate(n=800):
        if raw.salary_min:
            from app.ml.features import province_from_location, seniority_from_title

            rows.append(
                {
                    "title": raw.title,
                    "skills": [s.name for s in extract_skills(raw.title + " " + raw.description)],
                    "seniority": seniority_from_title(raw.title),
                    "province": province_from_location(raw.location),
                    "remote": bool(raw.remote),
                    "salary": (raw.salary_min + raw.salary_max) / 2,
                }
            )
    model = train(rows)
    assert model is not None
    assert model.metrics["mae"] < model.metrics["baseline_mae"]
    assert model.metrics["r2"] > 0.5
    senior = model.predict("Senior Machine Learning Engineer", ["Python", "PyTorch"], "senior", "ON", False)
    intern = model.predict("Intern - Data Analyst", ["Excel"], "intern", "AB", False)
    assert senior > intern


def test_train_needs_enough_rows():
    assert train([]) is None
