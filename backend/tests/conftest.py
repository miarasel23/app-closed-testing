"""Pytest fixtures using an isolated SQLite test database."""

import os
import tempfile

# Override settings BEFORE importing app modules
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ["STORAGE_BACKEND"] = "local"
os.environ["LOCAL_STORAGE_PATH"] = tempfile.mkdtemp(prefix="apptesthub_test_storage_")

from fastapi.testclient import TestClient
import pytest

from app.core.database import Base, SessionLocal, engine
from app.core.seed import seed_defaults
from app.main import fastapi_app


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_defaults(db)
    finally:
        db.close()
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client():
    with TestClient(fastapi_app) as c:
        yield c
