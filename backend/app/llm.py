"""Optional LLM provider adapter.

The app works offline by default. When a provider key is set, this adapter
can call OpenAI, Azure OpenAI, Anthropic, or Amazon Bedrock through the
LangChain partner packages. Every call records tokens and cost.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from sqlalchemy.orm import Session

from .config import Settings, get_settings
from .models import LLMCall

logger = logging.getLogger("protocolpilot.llm")

# Approximate list prices in USD per one million tokens, for cost tracking.
PRICES = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "claude-3-5-haiku-latest": (0.80, 4.00),
    "anthropic.claude-3-haiku-20240307-v1:0": (0.25, 1.25),
}


class LLMNotConfigured(RuntimeError):
    """Raised when a provider call is requested in offline mode."""


@dataclass
class LLMResult:
    text: str
    tokens_in: int
    tokens_out: int
    cost_usd: float
    provider: str
    model: str


class LLMClient:
    """One small adapter for all supported LLM providers."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @property
    def provider(self) -> str:
        return self.settings.llm_provider.lower()

    @property
    def enabled(self) -> bool:
        return self.settings.llm_enabled

    @property
    def model(self) -> str:
        provider = self.provider
        if provider == "openai":
            return self.settings.openai_model
        if provider == "azure_openai":
            return self.settings.azure_openai_deployment or "azure-deployment"
        if provider == "anthropic":
            return self.settings.anthropic_model
        if provider == "bedrock":
            return self.settings.bedrock_model_id
        return "offline"

    def status(self) -> dict:
        return {"provider": self.provider, "enabled": self.enabled, "model": self.model}

    def _build_chat_model(self):
        provider = self.provider
        if provider == "openai":
            from langchain_openai import ChatOpenAI

            return ChatOpenAI(model=self.settings.openai_model, api_key=self.settings.openai_api_key, temperature=0.2)
        if provider == "azure_openai":
            from langchain_openai import AzureChatOpenAI

            return AzureChatOpenAI(
                azure_endpoint=self.settings.azure_openai_endpoint,
                api_key=self.settings.azure_openai_api_key,
                azure_deployment=self.settings.azure_openai_deployment,
                api_version=self.settings.azure_openai_api_version,
                temperature=0.2,
            )
        if provider == "anthropic":
            from langchain_anthropic import ChatAnthropic

            return ChatAnthropic(model=self.settings.anthropic_model, api_key=self.settings.anthropic_api_key, temperature=0.2)
        if provider == "bedrock":
            from langchain_aws import ChatBedrockConverse

            return ChatBedrockConverse(model=self.settings.bedrock_model_id, region_name=self.settings.aws_region, temperature=0.2)
        raise LLMNotConfigured("No LLM provider is set. Running in offline mode.")

    def complete(self, system: str, prompt: str, purpose: str = "", db: Session | None = None) -> LLMResult:
        """Call the configured provider and record token cost."""
        if not self.enabled:
            raise LLMNotConfigured("No LLM provider key is set. Running in offline mode.")
        started = time.perf_counter()
        provider = self.provider
        model = self.model
        tokens_in = 0
        tokens_out = 0
        success = False
        try:
            chat = self._build_chat_model()
            response = chat.invoke([("system", system), ("human", prompt)])
            usage = getattr(response, "usage_metadata", None) or {}
            if not usage:
                usage = (getattr(response, "response_metadata", None) or {}).get("usage", {}) or {}
            tokens_in = int(usage.get("input_tokens", usage.get("prompt_tokens", 0)) or 0)
            tokens_out = int(usage.get("output_tokens", usage.get("completion_tokens", 0)) or 0)
            text = response.content if isinstance(response.content, str) else str(response.content)
            price_in, price_out = PRICES.get(model, (0.0, 0.0))
            cost = (tokens_in * price_in + tokens_out * price_out) / 1_000_000
            success = True
            return LLMResult(text=text, tokens_in=tokens_in, tokens_out=tokens_out, cost_usd=cost, provider=provider, model=model)
        finally:
            latency_ms = (time.perf_counter() - started) * 1000
            if db is not None:
                price_in, price_out = PRICES.get(model, (0.0, 0.0))
                cost = (tokens_in * price_in + tokens_out * price_out) / 1_000_000
                db.add(
                    LLMCall(
                        provider=provider,
                        model=model,
                        purpose=purpose,
                        tokens_in=tokens_in,
                        tokens_out=tokens_out,
                        cost_usd=cost,
                        latency_ms=round(latency_ms, 2),
                        success=success,
                    )
                )
                db.flush()
            logger.info(
                "llm_call",
                extra={
                    "provider": provider,
                    "model": model,
                    "purpose": purpose,
                    "tokens_in": tokens_in,
                    "tokens_out": tokens_out,
                    "latency_ms": round(latency_ms, 2),
                    "success": success,
                },
            )
