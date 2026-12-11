from datetime import datetime

from pydantic import BaseModel, Field


class JobOut(BaseModel):
    id: int
    source: str
    title: str
    company: str
    location: str
    province: str | None
    remote: bool
    url: str
    seniority: str
    category: str | None
    salary_annual: float | None
    posted_at: datetime
    closed: bool = False
    skills: list[str]


class JobDetail(JobOut):
    description: str


class JobPage(BaseModel):
    items: list[JobOut]
    total: int
    page: int
    page_size: int


class MatchRequest(BaseModel):
    resume_text: str = Field(min_length=30, max_length=50_000)
    seniority: str | None = None
    top_k: int = Field(20, ge=1, le=50)


class MatchItem(BaseModel):
    job: JobOut
    score: float
    text_similarity: float
    skill_coverage: float
    matched_skills: list[str]
    missing_skills: list[str]


class MatchResponse(BaseModel):
    resume_skills: list[str]
    matches: list[MatchItem]
    skill_gaps: list[dict]
    jobs_considered: int


class SalaryRequest(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    skills: list[str] = []
    seniority: str = "entry"
    province: str | None = None
    remote: bool = False


class SalaryResponse(BaseModel):
    predicted_salary: float
    currency: str = "CAD"
    model_mae: float | None
    model_trained_at: datetime
