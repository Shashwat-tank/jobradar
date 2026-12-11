import io
import time

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import analytics
from ..db import Job, JobSkill, ModelArtifact, get_session
from ..ml.matcher import JobDoc, match_resume, skill_gaps
from ..ml.salary import TrainedModel
from ..ml.skills import CATEGORY_LABELS, all_skills
from ..schemas import JobDetail, JobOut, JobPage, MatchItem, MatchRequest, MatchResponse, SalaryRequest, SalaryResponse

router = APIRouter(prefix="/api")
MAX_MATCH_POOL = 3000
MAX_UPLOAD_BYTES = 5 * 1024 * 1024


def job_out(job: Job) -> JobOut:
    return JobOut(
        id=job.id,
        source=job.source,
        title=job.title,
        company=job.company,
        location=job.location,
        province=job.province,
        remote=job.remote,
        url=job.url,
        seniority=job.seniority,
        category=job.category,
        salary_annual=job.salary_annual,
        posted_at=job.posted_at,
        closed=job.closed_at is not None,
        skills=sorted(s.skill for s in job.skills),
    )


# ---------- analytics ----------


@router.get("/overview")
def overview(days: int | None = Query(None, ge=1, le=365), db: Session = Depends(get_session)):
    return analytics.overview(db, days)


@router.get("/skills/top")
def top_skills(
    days: int | None = Query(None, ge=1, le=365),
    category: str | None = None,
    seniority: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_session),
):
    return analytics.top_skills(db, days, category, seniority, limit)


@router.get("/skills/trends")
def skill_trends(
    skills: str = Query(..., description="Comma-separated skill names"),
    weeks: int = Query(12, ge=2, le=52),
    db: Session = Depends(get_session),
):
    names = [s.strip() for s in skills.split(",") if s.strip()][:8]
    return analytics.skill_trends(db, names, weeks)


@router.get("/skills/detail/{skill}")
def skill_detail(skill: str, days: int | None = Query(None, ge=1, le=365), db: Session = Depends(get_session)):
    detail = analytics.skill_detail(db, skill, days)
    if detail is None:
        raise HTTPException(404, f"No jobs mention {skill}")
    return detail


@router.get("/salary/by-skill")
def salary_by_skill(
    days: int | None = Query(None, ge=1, le=365), min_jobs: int = Query(5, ge=1), db: Session = Depends(get_session)
):
    return analytics.salary_by_skill(db, days, min_jobs)


@router.get("/locations")
def locations(days: int | None = Query(None, ge=1, le=365), db: Session = Depends(get_session)):
    return analytics.locations(db, days)


@router.get("/taxonomy")
def taxonomy():
    return {"categories": CATEGORY_LABELS, "skills": all_skills()}


# ---------- jobs ----------


@router.get("/jobs", response_model=JobPage)
def list_jobs(
    q: str | None = None,
    skill: str | None = None,
    seniority: str | None = None,
    province: str | None = None,
    remote: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_session),
):
    stmt = select(Job).where(Job.closed_at.is_(None))
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(Job.title).like(like), func.lower(Job.company).like(like)))
    if skill:
        stmt = stmt.where(Job.id.in_(select(JobSkill.job_id).where(JobSkill.skill == skill)))
    if seniority:
        stmt = stmt.where(Job.seniority == seniority)
    if province:
        stmt = stmt.where(Job.province == province)
    if remote is not None:
        stmt = stmt.where(Job.remote.is_(remote))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.options(selectinload(Job.skills)).order_by(Job.posted_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return JobPage(items=[job_out(j) for j in rows], total=total, page=page, page_size=page_size)


@router.get("/jobs/{job_id}", response_model=JobDetail)
def get_job(job_id: int, db: Session = Depends(get_session)):
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return JobDetail(**job_out(job).model_dump(), description=job.description)


# ---------- ML: resume matching ----------


def _run_match(db: Session, resume_text: str, seniority: str | None, top_k: int) -> MatchResponse:
    stmt = (
        select(Job)
        .where(Job.closed_at.is_(None))
        .options(selectinload(Job.skills))
        .order_by(Job.posted_at.desc())
        .limit(MAX_MATCH_POOL)
    )
    if seniority:
        stmt = stmt.where(Job.seniority == seniority)
    jobs = db.scalars(stmt).all()
    by_id = {j.id: j for j in jobs}
    docs = [JobDoc(j.id, j.title, j.company, j.description, [s.skill for s in j.skills]) for j in jobs]
    resume_skills, matches = match_resume(resume_text, docs, top_k)
    return MatchResponse(
        resume_skills=resume_skills,
        matches=[
            MatchItem(job=job_out(by_id[m.job_id]), **{k: v for k, v in m.__dict__.items() if k != "job_id"}) for m in matches
        ],
        skill_gaps=skill_gaps(matches),
        jobs_considered=len(docs),
    )


@router.post("/match", response_model=MatchResponse)
def match(req: MatchRequest, db: Session = Depends(get_session)):
    return _run_match(db, req.resume_text, req.seniority, req.top_k)


@router.post("/match/upload", response_model=MatchResponse)
async def match_upload(file: UploadFile = File(...), seniority: str | None = None, db: Session = Depends(get_session)):
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File too large (max 5 MB)")
    name = (file.filename or "").lower()
    if name.endswith(".pdf") or data[:4] == b"%PDF":
        from pypdf import PdfReader

        try:
            text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages[:10])
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(400, "Could not read that PDF") from exc
    else:
        text = data.decode("utf-8", errors="ignore")
    if len(text.strip()) < 30:
        raise HTTPException(400, "Couldn't find enough text in the file. Try pasting your resume instead.")
    return _run_match(db, text, seniority, 20)


# ---------- ML: salary model ----------

_model_cache: dict = {"id": None, "model": None, "row": None, "checked": 0.0}


def latest_model(db: Session) -> tuple[TrainedModel, ModelArtifact] | None:
    now = time.monotonic()
    if _model_cache["model"] is not None and now - _model_cache["checked"] < 300:
        return _model_cache["model"], _model_cache["row"]
    row = db.scalar(
        select(ModelArtifact).where(ModelArtifact.name == "salary").order_by(ModelArtifact.created_at.desc()).limit(1)
    )
    _model_cache["checked"] = now
    if row is None:
        return None
    if row.id != _model_cache["id"]:
        _model_cache.update(id=row.id, model=TrainedModel.loads(row.blob, row.metrics), row=row)
    return _model_cache["model"], _model_cache["row"]


@router.get("/model")
def model_info(db: Session = Depends(get_session)):
    found = latest_model(db)
    if found is None:
        return {"trained": False}
    model, row = found
    return {"trained": True, "trained_at": row.created_at, "metrics": row.metrics, "top_skills": model.top_coefficients()}


@router.post("/salary/predict", response_model=SalaryResponse)
def predict_salary(req: SalaryRequest, db: Session = Depends(get_session)):
    found = latest_model(db)
    if found is None:
        raise HTTPException(503, "The salary model hasn't been trained yet")
    model, row = found
    value = model.predict(req.title, req.skills, req.seniority, req.province, req.remote)
    return SalaryResponse(predicted_salary=round(value, -2), model_mae=row.metrics.get("mae"), model_trained_at=row.created_at)
