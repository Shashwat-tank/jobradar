"""Salary prediction model.

A ridge regression on log(salary) using the job title (TF-IDF), the extracted
skills (multi-hot), seniority, province and a remote flag. Trained by the daily
pipeline on postings that list a salary, then stored in the database.
"""

import io
from dataclasses import dataclass

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder

MIN_TRAINING_ROWS = 40
FEATURES = ["title", "skills_text", "seniority", "province", "remote"]


def _skills_tokenizer(text: str) -> list[str]:
    return [s for s in text.split("|") if s]


def _to_float(x):
    return np.asarray(x, dtype=float)


def build_pipeline() -> Pipeline:
    pre = ColumnTransformer(
        [
            ("title", TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True), "title"),
            (
                "skills",
                TfidfVectorizer(
                    tokenizer=_skills_tokenizer, token_pattern=None, lowercase=False, use_idf=False, norm=None, binary=True
                ),
                "skills_text",
            ),
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["seniority", "province"]),
            ("remote", FunctionTransformer(_to_float, feature_names_out="one-to-one"), ["remote"]),
        ]
    )
    return Pipeline([("features", pre), ("model", RidgeCV(alphas=np.logspace(-2, 2, 9)))])


def to_frame(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    df["skills_text"] = df["skills"].apply(lambda s: "|".join(s))
    df["province"] = df["province"].fillna("Remote/Other")
    df["remote"] = df["remote"].astype(int)
    return df


@dataclass
class TrainedModel:
    pipeline: Pipeline
    metrics: dict

    def predict(self, title: str, skills: list[str], seniority: str, province: str | None, remote: bool) -> float:
        df = to_frame([{"title": title, "skills": skills, "seniority": seniority, "province": province, "remote": remote}])
        return float(np.expm1(self.pipeline.predict(df[FEATURES])[0]))

    def top_coefficients(self, n: int = 12) -> list[dict]:
        """The skills that push predicted salary up the most (interpretability)."""
        features = self.pipeline.named_steps["features"]
        model = self.pipeline.named_steps["model"]
        names = features.get_feature_names_out()
        coefs = model.coef_
        out = [
            {"skill": name.split("__", 1)[1], "effect_pct": round((np.exp(c) - 1) * 100, 1)}
            for name, c in zip(names, coefs, strict=True)
            if name.startswith("skills__")
        ]
        out.sort(key=lambda d: d["effect_pct"], reverse=True)
        return out[:n]

    def dumps(self) -> bytes:
        buf = io.BytesIO()
        joblib.dump(self.pipeline, buf)
        return buf.getvalue()

    @classmethod
    def loads(cls, blob: bytes, metrics: dict) -> "TrainedModel":
        return cls(joblib.load(io.BytesIO(blob)), metrics)


def train(rows: list[dict], random_state: int = 42) -> TrainedModel | None:
    """Train on rows with keys title, skills, seniority, province, remote, salary."""
    if len(rows) < MIN_TRAINING_ROWS:
        return None
    df = to_frame(rows)
    y = np.log1p(df["salary"].astype(float))
    X_train, X_test, y_train, y_test = train_test_split(df[FEATURES], y, test_size=0.2, random_state=random_state)
    pipe = build_pipeline().fit(X_train, y_train)
    pred = np.expm1(pipe.predict(X_test))
    actual = np.expm1(y_test)
    baseline = np.full_like(actual, np.expm1(y_train).median())
    metrics = {
        "rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "mae": round(float(mean_absolute_error(actual, pred)), 0),
        "baseline_mae": round(float(mean_absolute_error(actual, baseline)), 0),
        "r2": round(float(r2_score(np.log1p(actual), np.log1p(pred))), 3),
        "alpha": float(pipe.named_steps["model"].alpha_),
    }
    # Refit on everything for serving, keep the held-out metrics.
    final = build_pipeline().fit(df[FEATURES], y)
    return TrainedModel(final, metrics)
