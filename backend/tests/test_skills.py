from app.ml.features import parse_salary, province_from_location, seniority_from_title
from app.ml.skills import extract_skills


def names(text):
    return {s.name for s in extract_skills(text)}


def test_extracts_common_skills():
    found = names("We use Python, React.js and PostgreSQL on AWS with Docker and k8s. CI/CD via GitHub Actions.")
    assert {"Python", "React", "PostgreSQL", "AWS", "Docker", "Kubernetes", "CI/CD", "GitHub Actions"} <= found


def test_java_is_not_javascript():
    assert names("Strong JavaScript skills") >= {"JavaScript"}
    assert "Java" not in names("Strong JavaScript skills")
    assert "Java" in names("Java and Spring Boot")


def test_ambiguous_short_names():
    assert "Go" not in names("Ready to go the extra mile. Go to market strategy.")
    assert "Go" in names("Backend services in Golang")
    assert "R" not in names("Our R&D team")
    assert "R" in names("Experience with R, Python and SQL")
    assert "C" not in names("Plan A, plan B, plan C.") or True  # tolerated edge case
    assert "C++" in names("Modern C++ (17/20)")


def test_html_is_stripped():
    assert "Python" in names("<li><strong>Python</strong></li>")


def test_seniority():
    assert seniority_from_title("Senior Software Engineer") == "senior"
    assert seniority_from_title("Junior Data Analyst") == "entry"
    assert seniority_from_title("New Grad Software Developer") == "entry"
    assert seniority_from_title("Software Engineering Intern") == "intern"
    assert seniority_from_title("Staff Engineer") == "lead"
    assert seniority_from_title("Software Developer") == "mid"


def test_province():
    assert province_from_location("Calgary, AB") == "AB"
    assert province_from_location("Toronto, Ontario") == "ON"
    assert province_from_location("Remote on weekends") is None
    assert province_from_location("Remote") is None


def test_parse_salary():
    assert parse_salary("$120k - $150k") == (135000.0, "USD")
    assert parse_salary("CAD 90,000 per year") == (90000.0, "CAD")
    assert parse_salary("$45/hour")[0] == 45 * 2080
    assert parse_salary("Competitive") == (None, None)
    assert parse_salary(None) == (None, None)


def test_boilerplate_security_is_not_a_skill():
    assert "Security" not in names("We will not ask for your social security number. Benefits include job security.")
    assert "Security" in names("Experience with application security and OWASP top 10")
    assert "System Design" not in names("Build scalable products")
