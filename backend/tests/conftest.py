from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


TEST_ROOT = Path(tempfile.mkdtemp(prefix="media-hub-tests-"))
os.environ["APP_ENV"] = "test"
os.environ["AI_PROVIDER"] = "mock"
os.environ["DATABASE_PATH"] = str(TEST_ROOT / "mediahub.db")
os.environ["MEDIA_ROOT"] = str(TEST_ROOT / "media")
os.environ["RENDER_WIDTH"] = "180"
os.environ["RENDER_HEIGHT"] = "320"
os.environ["MIN_CLIP_DURATION_SECONDS"] = "1"
os.environ["MAX_CLIP_DURATION_SECONDS"] = "90"

from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.services.storage import ensure_storage
from app.settings import get_settings


ensure_storage(get_settings())
Base.metadata.create_all(engine)


@pytest.fixture(autouse=True)
def clean_database() -> Generator[None, None, None]:
    with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())
    yield


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    with TestClient(app) as test_client:
        yield test_client


def pytest_sessionfinish(session, exitstatus) -> None:
    del session, exitstatus
    engine.dispose()
    shutil.rmtree(TEST_ROOT, ignore_errors=True)
