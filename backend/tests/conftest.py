"""Shared pytest fixtures.

Tests use SQLite by default. When DATABASE_URL points to PostgreSQL (the CI
pgvector job), the same fixtures run against that database instead.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
EXTERNAL_PG = os.getenv("DATABASE_URL", "").lower().startswith("postgresql")

if not EXTERNAL_PG:
    os.environ["DATABASE_URL"] = "sqlite:///./storage/test_protocolpilot.db"
    os.environ["STORAGE_DIR"] = "./storage/test"
    db_file = BACKEND_DIR / "storage" / "test_protocolpilot.db"
    if db_file.exists():
        db_file.unlink()
    shutil.rmtree(BACKEND_DIR / "storage" / "test", ignore_errors=True)

os.environ["AUTO_SEED"] = "false"
os.environ["APP_ENV"] = "test"
os.environ["LLM_PROVIDER"] = "offline"
os.environ["RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ.pop("REDIS_URL", None)
os.environ["PYTHONIOENCODING"] = "utf-8"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed import reset_all_data, seed_demo_data  # noqa: E402

DATA_DIR = get_settings().data_path


def pdf_bytes(filename: str) -> bytes:
    """Read one bundled synthetic PDF."""
    return (DATA_DIR / "protocols" / filename).read_bytes()


TOKENS: dict[str, str] = {}


@pytest.fixture(scope="session")
def client():
    """Start the app once, clear old rows, and sign in as the demo coordinator."""
    init_db()
    with SessionLocal() as db:
        reset_all_data(db)
    with TestClient(app) as test_client:
        coordinator = test_client.post("/api/auth/login", json={"user_key": "coordinator"}).json()["token"]
        reviewer = test_client.post("/api/auth/login", json={"user_key": "reviewer"}).json()["token"]
        TOKENS["coordinator"] = coordinator
        TOKENS["reviewer"] = reviewer
        test_client.headers.update({"Authorization": f"Bearer {coordinator}"})
        yield test_client


@pytest.fixture
def coordinator_headers():
    """Auth header for the demo study coordinator."""
    return {"Authorization": f"Bearer {TOKENS['coordinator']}"}


@pytest.fixture
def reviewer_headers():
    """Auth header for the demo principal reviewer."""
    return {"Authorization": f"Bearer {TOKENS['reviewer']}"}


@pytest.fixture(scope="session", autouse=True)
def seeded_database(client):
    """Seed the four demo protocols once for the whole test session."""
    with SessionLocal() as db:
        protocols = seed_demo_data(db)
        assert len(protocols) == 4
    return protocols


@pytest.fixture
def upload_base(client):
    """Return a helper that uploads a synthetic base PDF as a fresh protocol."""
    def _upload(filename: str = "HT-301_v1.0.pdf") -> dict:
        response = client.post(
            "/api/protocols/upload",
            files={"file": (filename, pdf_bytes(filename), "application/pdf")},
        )
        assert response.status_code == 201, response.text
        return response.json()

    return _upload


@pytest.fixture
def upload_amendment(client):
    """Return a helper that uploads a synthetic amendment PDF."""
    def _upload(protocol_id: int, filename: str = "HT-301_v2.0_amendment.pdf") -> dict:
        response = client.post(
            f"/api/protocols/{protocol_id}/amendments",
            files={"file": (filename, pdf_bytes(filename), "application/pdf")},
        )
        assert response.status_code == 201, response.text
        return response.json()

    return _upload
