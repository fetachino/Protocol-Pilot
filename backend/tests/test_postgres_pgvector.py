"""PostgreSQL + pgvector integration test. Skipped on SQLite runs."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from app.config import get_settings
from app.db import SessionLocal

pytestmark = pytest.mark.skipif(not get_settings().is_postgres, reason="Runs only when DATABASE_URL points to PostgreSQL")


def test_pgvector_extension_column_and_similarity_query(client):
    health = client.get("/health").json()
    assert health["database"] == "postgresql"
    assert health["vector_store"] == "pgvector"

    with SessionLocal() as db:
        column_type = db.execute(
            text(
                "SELECT udt_name FROM information_schema.columns "
                "WHERE table_name = 'chunks' AND column_name = 'embedding'"
            )
        ).scalar()
        assert column_type == "vector"
        chunk_count = db.execute(text("SELECT COUNT(*) FROM chunks")).scalar()
        assert chunk_count > 0

    protocols = client.get("/api/protocols").json()["protocols"]
    seeded = next(item for item in protocols if item["protocol_number"] == "HT-301" and item["version_label"] == "2.0 Amendment 1")
    answer = client.post(f"/api/protocols/{seeded['id']}/ask", json={"question": "What is the HbA1c range?"})
    assert answer.status_code == 200
    body = answer.json()
    assert body["found"] is True
    assert body["citations"][0]["page"] == 3
    assert "between 7.0% and 10.5%" in body["citations"][0]["quote"]


def test_pgvector_upload_runs_and_searches(client, upload_base):
    protocol = upload_base("HT-402_v1.0.pdf")
    answer = client.post(f"/api/protocols/{protocol['id']}/ask", json={"question": "When is Visit 4?"})
    assert answer.status_code == 200
    assert answer.json()["found"] is True
    assert answer.json()["citations"][0]["page"] == 4
