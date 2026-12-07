import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import RedirectResponse

from .api.routes import router
from .config import get_settings
from .db import init_db

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    url = get_settings().sqlalchemy_url
    logging.getLogger("jobradar").info("database backend: %s", url.split(":", 1)[0])
    if url.startswith("sqlite") and os.environ.get("RENDER"):
        raise RuntimeError("DATABASE_URL is not set on Render. Add it under Environment (key DATABASE_URL, no quotes).")
    init_db()
    yield


app = FastAPI(
    title="JobRadar API",
    description="Canadian tech job market analytics and ML resume matching.",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
app.include_router(router)


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")


@app.get("/health")
def health():
    return {"status": "ok"}
