"""Audit, metrics, queue, storage, worker, and LLM adapter tests."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.config import Settings, get_settings
from app.llm import LLMClient, LLMNotConfigured
from app.observability import iso, log_stage, prometheus_text
from app.queue import get_event_queue
from app.storage import LocalStorage, S3Storage, StorageError, get_storage
from app.worker import run_worker


def test_checklist_update_and_audit(client, upload_base):
    protocol = upload_base("HT-402_v1.0.pdf")
    pid = protocol["id"]
    items = client.get(f"/api/protocols/{pid}/checklist").json()["items"]
    assert len(items) == 14
    item = items[0]

    done = client.patch(f"/api/checklist/{item['id']}", json={"status": "done", "actor": "Site Coordinator"})
    assert done.status_code == 200
    assert done.json()["status"] == "done"
    assert done.json()["done_at"] is not None

    reopened = client.patch(f"/api/checklist/{item['id']}", json={"status": "open", "actor": "Site Coordinator"})
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "open"
    assert reopened.json()["done_at"] is None

    bad = client.patch(f"/api/checklist/{item['id']}", json={"status": "paused"})
    assert bad.status_code == 422
    assert client.patch("/api/checklist/999999", json={"status": "done"}).status_code == 404

    audit = client.get(f"/api/protocols/{pid}/audit?limit=100").json()["events"]
    updates = [event for event in audit if event["action"] == "checklist_updated"]
    assert len(updates) == 2
    assert updates[0]["summary"]
    assert updates[0]["citations"][0]["page"] == item["page"]


def test_queue_and_worker_fallback(capsys):
    queue = get_event_queue()
    assert queue.mode == "inline"
    assert queue.publish({"type": "test_event", "value": 1}) == "inline"
    assert run_worker(redis_url=None, max_events=1) == 0


def test_llm_adapter_modes_and_offline_error():
    offline = LLMClient(Settings(llm_provider="offline"))
    assert offline.enabled is False
    assert offline.provider == "offline"
    assert offline.model == "offline"
    assert offline.status()["enabled"] is False
    with pytest.raises(LLMNotConfigured):
        offline.complete("system", "hello")
    with pytest.raises(LLMNotConfigured):
        offline._build_chat_model()

    openai = LLMClient(Settings(llm_provider="openai", openai_api_key="test-key", openai_model="gpt-4o-mini"))
    assert openai.enabled is True
    assert openai.model == "gpt-4o-mini"

    azure = LLMClient(Settings(llm_provider="azure_openai", azure_openai_endpoint="https://example.test", azure_openai_api_key="test", azure_openai_deployment="dep"))
    assert azure.enabled is True and azure.model == "dep"
    assert LLMClient(Settings(llm_provider="azure_openai")).enabled is False

    anthropic = LLMClient(Settings(llm_provider="anthropic", anthropic_api_key="test"))
    assert anthropic.enabled is True and anthropic.model == "claude-3-5-haiku-latest"
    assert LLMClient(Settings(llm_provider="anthropic")).enabled is False

    bedrock = LLMClient(Settings(llm_provider="bedrock"))
    assert bedrock.enabled is True
    unknown = LLMClient(Settings(llm_provider="made_up"))
    assert unknown.enabled is False
    with pytest.raises(LLMNotConfigured):
        unknown._build_chat_model()


def test_storage_helpers(tmp_path):
    local = LocalStorage(tmp_path)
    saved = local.save_pdf("My Protocol!.pdf", b"%PDF-1.4 test")
    assert saved.endswith(".pdf")
    assert (tmp_path / "uploads").exists()
    assert isinstance(get_storage(), LocalStorage) or isinstance(get_storage(), S3Storage)
    s3 = S3Storage("synthetic-bucket", "us-east-1")
    assert s3.bucket == "synthetic-bucket" and s3._client is None
    assert issubclass(StorageError, RuntimeError)


def test_iso_and_prometheus_helpers(caplog):
    assert iso(None) is None
    assert iso(datetime(2026, 1, 2, 3, 4, 5)).startswith("2026-01-02T03:04:05")
    assert iso(datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)).endswith("Z")
    with caplog.at_level("INFO"):
        log_stage("unit_test_stage", 1.25, protocol_id=1)
    assert any(getattr(record, "stage", None) == "unit_test_stage" for record in caplog.records)
    text = prometheus_text().decode("utf-8")
    assert "protocolpilot_documents_total" in text
    assert get_settings().app_name == "ProtocolPilot API"


def test_demo_reset_restores_four_seeded_protocols(client):
    response = client.post("/api/demo/reset")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "protocols": 4}
    protocols = client.get("/api/protocols").json()["protocols"]
    assert len(protocols) == 4
    assert {item["protocol_number"] for item in protocols} == {"HT-301", "HT-402", "HT-501", "HT-601"}
    dashboard = client.get("/api/dashboard").json()
    assert dashboard["stats"]["open_reviews"] == 2
    assert dashboard["stats"]["patients"] == 12
