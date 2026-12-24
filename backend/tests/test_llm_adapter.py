"""LLM adapter tests with fake provider packages and a fake chat model."""

from __future__ import annotations

import sys
import types

import pytest

from app.config import Settings
from app.db import SessionLocal
from app.llm import LLMClient, LLMNotConfigured
from app.models import LLMCall
from app.worker import run_worker


class FakeChat:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error

    def invoke(self, messages):
        if self.error:
            raise self.error
        return self.response


class FakeResponse:
    content = "Structured reply"
    usage_metadata = {"input_tokens": 1000, "output_tokens": 500}


def test_llm_complete_records_tokens_and_cost():
    client = LLMClient(Settings(llm_provider="openai", openai_api_key="test-key", openai_model="gpt-4o-mini"))
    client._build_chat_model = lambda: FakeChat(response=FakeResponse())
    with SessionLocal() as db:
        result = client.complete("system", "prompt", purpose="unit_test", db=db)
        db.commit()
        row = db.query(LLMCall).order_by(LLMCall.id.desc()).first()
        assert row is not None
        assert row.success is True
        assert row.purpose == "unit_test"
        assert row.tokens_in == 1000 and row.tokens_out == 500
        assert row.cost_usd == pytest.approx(0.00045)
        db.delete(row)
        db.commit()
    assert result.text == "Structured reply"
    assert result.tokens_in == 1000 and result.tokens_out == 500
    assert result.cost_usd == pytest.approx(0.00045)
    assert result.provider == "openai" and result.model == "gpt-4o-mini"


def test_llm_error_is_recorded_and_raised():
    client = LLMClient(Settings(llm_provider="anthropic", anthropic_api_key="test-key"))
    client._build_chat_model = lambda: FakeChat(error=RuntimeError("provider failed"))
    with SessionLocal() as db:
        with pytest.raises(RuntimeError, match="provider failed"):
            client.complete("system", "prompt", purpose="unit_fail", db=db)
        db.commit()
        row = db.query(LLMCall).order_by(LLMCall.id.desc()).first()
        assert row is not None
        assert row.success is False
        assert row.cost_usd == 0
        db.delete(row)
        db.commit()


def test_provider_builders_pass_settings(monkeypatch):
    captured: dict[str, dict] = {}

    class FakeOpenAI:
        def __init__(self, **kwargs):
            captured["openai"] = kwargs

    class FakeAzure:
        def __init__(self, **kwargs):
            captured["azure"] = kwargs

    class FakeAnthropic:
        def __init__(self, **kwargs):
            captured["anthropic"] = kwargs

    class FakeBedrock:
        def __init__(self, **kwargs):
            captured["bedrock"] = kwargs

    openai_module = types.ModuleType("langchain_openai")
    openai_module.ChatOpenAI = FakeOpenAI
    openai_module.AzureChatOpenAI = FakeAzure
    anthropic_module = types.ModuleType("langchain_anthropic")
    anthropic_module.ChatAnthropic = FakeAnthropic
    aws_module = types.ModuleType("langchain_aws")
    aws_module.ChatBedrockConverse = FakeBedrock
    monkeypatch.setitem(sys.modules, "langchain_openai", openai_module)
    monkeypatch.setitem(sys.modules, "langchain_anthropic", anthropic_module)
    monkeypatch.setitem(sys.modules, "langchain_aws", aws_module)

    LLMClient(Settings(llm_provider="openai", openai_api_key="k", openai_model="gpt-4o-mini"))._build_chat_model()
    LLMClient(
        Settings(
            llm_provider="azure_openai",
            azure_openai_endpoint="https://example.test",
            azure_openai_api_key="k",
            azure_openai_deployment="dep",
        )
    )._build_chat_model()
    LLMClient(Settings(llm_provider="anthropic", anthropic_api_key="k"))._build_chat_model()
    LLMClient(Settings(llm_provider="bedrock", aws_region="us-west-2"))._build_chat_model()

    assert captured["openai"]["model"] == "gpt-4o-mini"
    assert captured["azure"]["azure_deployment"] == "dep"
    assert captured["anthropic"]["model"] == "claude-3-5-haiku-latest"
    assert captured["bedrock"]["region_name"] == "us-west-2"

    with pytest.raises(LLMNotConfigured):
        LLMClient(Settings(llm_provider="made_up"))._build_chat_model()


def test_worker_reads_fake_redis_events(monkeypatch, caplog):
    payloads = ["not-json", '{"type": "audit", "value": 1}']

    class FakeRedis:
        def brpop(self, _queue, timeout=2):
            return (_queue, payloads.pop(0)) if payloads else None

    class FakeRedisModule:
        @staticmethod
        def from_url(url, decode_responses=True):
            return FakeRedis()

    monkeypatch.setitem(sys.modules, "redis", FakeRedisModule)
    with caplog.at_level("INFO"):
        assert run_worker(redis_url="redis://example.test:6379/0", max_events=1) == 1
    assert any(record.message == "worker_bad_payload" for record in caplog.records)
    assert any(record.message == "queue_event" for record in caplog.records)
