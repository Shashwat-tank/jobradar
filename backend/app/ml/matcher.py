"""Resume-to-job matching.

Score = 60% text similarity (TF-IDF cosine, rescaled across the candidate set)
      + 40% skill coverage (share of the job's extracted skills found in the resume).

TF-IDF is cheap enough to fit on a few thousand postings per request batch and
needs no GPU or paid API, which keeps the app free to host.
"""

from collections import Counter
from dataclasses import dataclass, field

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

from .skills import clean_text, extract_skills

TEXT_WEIGHT = 0.6
SKILL_WEIGHT = 0.4


@dataclass
class JobDoc:
    id: int
    title: str
    company: str
    text: str
    skills: list[str]
    extra: dict = field(default_factory=dict)


@dataclass
class MatchResult:
    job_id: int
    score: float
    text_similarity: float
    skill_coverage: float
    matched_skills: list[str]
    missing_skills: list[str]


def _rescale(values: np.ndarray) -> np.ndarray:
    """Map raw cosine similarities to 0..1 so a typical good match reads near 1."""
    if values.size == 0:
        return values
    top = float(np.percentile(values, 99)) or 1.0
    return np.clip(values / top, 0, 1)


def match_resume(resume_text: str, jobs: list[JobDoc], top_k: int = 20) -> tuple[list[str], list[MatchResult]]:
    """Rank `jobs` against the resume. Returns (resume skills, top matches)."""
    resume_clean = clean_text(resume_text)
    resume_skills = {s.name for s in extract_skills(resume_clean)}
    if not jobs:
        return sorted(resume_skills), []

    corpus = [f"{j.title} {j.title} {clean_text(j.text)}" for j in jobs]
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=1, max_df=0.9, sublinear_tf=True)
    job_matrix = vectorizer.fit_transform(corpus)
    resume_vec = vectorizer.transform([resume_clean])
    sims = linear_kernel(resume_vec, job_matrix).ravel()
    text_scores = _rescale(sims)

    results: list[MatchResult] = []
    for idx, job in enumerate(jobs):
        job_skills = set(job.skills)
        matched = sorted(job_skills & resume_skills)
        missing = sorted(job_skills - resume_skills)
        coverage = len(matched) / len(job_skills) if job_skills else 0.0
        score = TEXT_WEIGHT * float(text_scores[idx]) + SKILL_WEIGHT * coverage
        results.append(
            MatchResult(
                job_id=job.id,
                score=round(score * 100, 1),
                text_similarity=round(float(sims[idx]), 4),
                skill_coverage=round(coverage, 3),
                matched_skills=matched,
                missing_skills=missing,
            )
        )
    results.sort(key=lambda r: r.score, reverse=True)
    return sorted(resume_skills), results[:top_k]


def skill_gaps(matches: list[MatchResult], limit: int = 10) -> list[dict]:
    """Skills that show up most often as 'missing' across your best matches."""
    counts = Counter(skill for m in matches for skill in m.missing_skills)
    total = max(len(matches), 1)
    return [{"skill": s, "jobs": c, "share": round(c / total, 3)} for s, c in counts.most_common(limit)]
