"""Skill extraction: a curated taxonomy matched against job text with regexes.

Each skill has a canonical name, a category and a list of aliases. Ambiguous
short names (Go, R, C) get case-sensitive, context-aware patterns so that
"go to market" or "R&D" don't count as programming languages.
"""

import re
from dataclasses import dataclass
from functools import lru_cache

# canonical name -> (category, aliases). Aliases are case-insensitive unless
# they appear in CASE_SENSITIVE.
TAXONOMY: dict[str, tuple[str, list[str]]] = {
    # languages
    "Python": ("language", ["python"]),
    "Java": ("language", ["java(?!script)"]),
    "JavaScript": ("language", ["javascript", "ecmascript", "es6"]),
    "TypeScript": ("language", ["typescript"]),
    "C++": ("language", [r"c\+\+", "cpp"]),
    "C#": ("language", [r"c#", r"c sharp"]),
    "C": ("language", []),
    "Go": ("language", ["golang"]),
    "Rust": ("language", ["rust"]),
    "Ruby": ("language", ["ruby"]),
    "PHP": ("language", ["php"]),
    "Kotlin": ("language", ["kotlin"]),
    "Swift": ("language", ["swift"]),
    "Scala": ("language", ["scala"]),
    "R": ("language", []),
    "SQL": ("language", ["sql"]),
    "Bash": ("language", ["bash", "shell scripting"]),
    "MATLAB": ("language", ["matlab"]),
    "Dart": ("language", ["dart"]),
    # frontend
    "React": ("frontend", ["react", r"react\.js", "reactjs"]),
    "Next.js": ("frontend", [r"next\.js", "nextjs"]),
    "Angular": ("frontend", ["angular"]),
    "Vue": ("frontend", ["vue", r"vue\.js", "vuejs", "nuxt"]),
    "Svelte": ("frontend", ["svelte", "sveltekit"]),
    "HTML/CSS": ("frontend", ["html", "css", "html5", "css3"]),
    "Tailwind": ("frontend", ["tailwind", "tailwindcss"]),
    "Redux": ("frontend", ["redux"]),
    "React Native": ("frontend", ["react native"]),
    "Flutter": ("frontend", ["flutter"]),
    # backend
    "Node.js": ("backend", [r"node\.js", "nodejs", "node"]),
    "Express": ("backend", [r"express\.js", "expressjs"]),
    "Django": ("backend", ["django"]),
    "Flask": ("backend", ["flask"]),
    "FastAPI": ("backend", ["fastapi"]),
    "Spring": ("backend", ["spring boot", "spring"]),
    ".NET": ("backend", [r"\.net", "asp.net", "dotnet"]),
    "Rails": ("backend", ["rails", "ruby on rails"]),
    "Laravel": ("backend", ["laravel"]),
    "GraphQL": ("backend", ["graphql"]),
    "REST APIs": ("backend", ["rest", "restful", "rest api", "rest apis"]),
    "gRPC": ("backend", ["grpc"]),
    "Microservices": ("backend", ["microservices?"]),
    # databases
    "PostgreSQL": ("database", ["postgres", "postgresql"]),
    "MySQL": ("database", ["mysql", "mariadb"]),
    "MongoDB": ("database", ["mongodb", "mongo"]),
    "Redis": ("database", ["redis"]),
    "Elasticsearch": ("database", ["elasticsearch", "opensearch"]),
    "DynamoDB": ("database", ["dynamodb"]),
    "SQL Server": ("database", ["sql server", "mssql", "t-sql"]),
    "Oracle": ("database", ["oracle db", "oracle database", "pl/sql"]),
    "Cassandra": ("database", ["cassandra"]),
    "SQLite": ("database", ["sqlite"]),
    # cloud
    "AWS": ("cloud", ["aws", "amazon web services", "ec2", r"\bs3\b", "lambda"]),
    "Azure": ("cloud", ["azure"]),
    "GCP": ("cloud", ["gcp", "google cloud", "bigquery"]),
    "Serverless": ("cloud", ["serverless"]),
    "Cloudflare": ("cloud", ["cloudflare"]),
    "Vercel": ("cloud", ["vercel"]),
    # devops
    "Docker": ("devops", ["docker", "containers?"]),
    "Kubernetes": ("devops", ["kubernetes", "k8s", "eks", "gke", "aks"]),
    "Terraform": ("devops", ["terraform", "infrastructure as code", "iac"]),
    "Ansible": ("devops", ["ansible"]),
    "CI/CD": ("devops", ["ci/cd", "ci / cd", "continuous integration", "continuous delivery", "continuous deployment"]),
    "GitHub Actions": ("devops", ["github actions"]),
    "Jenkins": ("devops", ["jenkins"]),
    "Git": ("devops", ["git", "github", "gitlab", "bitbucket"]),
    "Linux": ("devops", ["linux", "unix"]),
    "Prometheus": ("devops", ["prometheus"]),
    "Grafana": ("devops", ["grafana"]),
    "Datadog": ("devops", ["datadog"]),
    # data
    "Pandas": ("data", ["pandas"]),
    "NumPy": ("data", ["numpy"]),
    "Spark": ("data", ["spark", "pyspark", "apache spark"]),
    "Hadoop": ("data", ["hadoop"]),
    "Kafka": ("data", ["kafka"]),
    "Airflow": ("data", ["airflow"]),
    "dbt": ("data", ["dbt"]),
    "Snowflake": ("data", ["snowflake"]),
    "Databricks": ("data", ["databricks"]),
    "Tableau": ("data", ["tableau"]),
    "Power BI": ("data", ["power bi", "powerbi"]),
    "Looker": ("data", ["looker"]),
    "Excel": ("data", ["excel"]),
    "ETL": ("data", ["etl", "elt", "data pipelines?"]),
    "Data Warehousing": ("data", ["data warehouse", "data warehousing", "redshift"]),
    "Statistics": ("data", ["statistics", "statistical", "a/b testing", "hypothesis testing"]),
    "Data Visualization": ("data", ["data visualization", "dashboards?"]),
    # ML / AI
    "Machine Learning": ("ml", ["machine learning", r"\bml\b"]),
    "Deep Learning": ("ml", ["deep learning", "neural networks?"]),
    "PyTorch": ("ml", ["pytorch", "torch"]),
    "TensorFlow": ("ml", ["tensorflow", "keras"]),
    "scikit-learn": ("ml", ["scikit-learn", "sklearn", "scikit learn"]),
    "NLP": ("ml", ["nlp", "natural language processing"]),
    "Computer Vision": ("ml", ["computer vision", "opencv"]),
    "LLMs": ("ml", ["llms?", "large language models?", "generative ai", "genai", "gpt", "prompt engineering"]),
    "RAG": ("ml", ["rag", "retrieval[- ]augmented generation", "vector databases?"]),
    "MLOps": ("ml", ["mlops", "mlflow", "kubeflow", "sagemaker", "vertex ai"]),
    "Hugging Face": ("ml", ["hugging ?face", "transformers"]),
    "XGBoost": ("ml", ["xgboost", "lightgbm"]),
    # practices
    "Agile": ("practice", ["agile", "scrum", "kanban"]),
    "Testing": ("practice", ["unit tests?", "unit testing", "tdd", "pytest", "jest", "cypress", "playwright", "selenium"]),
    "System Design": ("practice", ["system design", "distributed systems"]),
    # Plain "security" is everywhere in boilerplate (social security, security clearance), so only count real practice.
    "Security": (
        "practice",
        [
            "application security",
            "appsec",
            "cyber ?security",
            "infosec",
            "information security",
            "security engineering",
            "owasp",
            "oauth",
            "penetration testing",
            "threat modeling",
            "vulnerability management",
        ],
    ),
}

# Patterns for ambiguous names, matched case-sensitively against the raw text.
CASE_SENSITIVE: dict[str, list[str]] = {
    "Go": [r"\bGo\b(?=[\s,/)]*(?:lang|developer|engineer|services|microservices|,|/|\)|and\b|or\b))", r"\bGolang\b"],
    "R": [r"(?<![\w&])R(?=\s*(?:,|/|\)|programming|language|Studio|and Python|or Python))", r"\bRStudio\b"],
    "C": [r"(?<![\w+#/])C(?=\s*(?:,|/|\)|programming|language|and C\+\+|or C\+\+))", r"\bC/C\+\+"],
    "Swift": [r"\bSwift\b", r"\bSwiftUI\b"],
}

CATEGORY_LABELS = {
    "language": "Languages",
    "frontend": "Frontend",
    "backend": "Backend",
    "database": "Databases",
    "cloud": "Cloud",
    "devops": "DevOps",
    "data": "Data",
    "ml": "AI / ML",
    "practice": "Practices",
}


@dataclass(frozen=True)
class SkillHit:
    name: str
    category: str


@lru_cache
def _compiled() -> list[tuple[str, str, re.Pattern[str]]]:
    patterns: list[tuple[str, str, re.Pattern[str]]] = []
    for name, (category, aliases) in TAXONOMY.items():
        if name in CASE_SENSITIVE:
            for pat in CASE_SENSITIVE[name]:
                patterns.append((name, category, re.compile(pat)))
            # Swift also has an unambiguous lower-case alias list; skip it.
            continue
        if aliases:
            alt = "|".join(aliases)
            patterns.append((name, category, re.compile(rf"(?<![\w.+#-])(?:{alt})(?![\w+#-])", re.IGNORECASE)))
    return patterns


_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def clean_text(text: str) -> str:
    """Strip HTML tags and collapse whitespace."""
    import html

    return _WS_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", text or ""))).strip()


def extract_skills(text: str) -> list[SkillHit]:
    """Return the distinct skills mentioned in `text`, in taxonomy order."""
    text = clean_text(text)
    found: dict[str, SkillHit] = {}
    for name, category, pattern in _compiled():
        if name not in found and pattern.search(text):
            found[name] = SkillHit(name, category)
    return list(found.values())


def skill_category(name: str) -> str | None:
    entry = TAXONOMY.get(name)
    return entry[0] if entry else None


def all_skills() -> list[dict[str, str]]:
    return [{"name": n, "category": c} for n, (c, _) in TAXONOMY.items()]
