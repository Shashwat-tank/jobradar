import pytest
from fastapi.testclient import TestClient

from app import db as dbmod
from app.config import get_settings


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/test.db")
    get_settings.cache_clear()
    dbmod.reset_engine()
    from app.api import routes

    routes._model_cache.update(id=None, model=None, row=None, checked=0.0)
    from app.main import app

    with TestClient(app) as c:
        yield c
    dbmod.reset_engine()
    get_settings.cache_clear()


@pytest.fixture()
def seeded(client):
    from app.pipeline.demo import generate
    from app.pipeline.ingest import run

    stats = run(generate(n=300))
    assert stats["inserted"] > 0
    return client
