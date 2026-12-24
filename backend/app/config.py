"""Runtime settings. Secrets come from env vars, never from committed files."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent
DATA_DIR = BACKEND_DIR / "data"


class Settings(BaseSettings):
    """All settings can be set with matching uppercase env var names."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore", case_sensitive=False)

    app_name: str = "ProtocolPilot API"
    app_version: str = "1.0.0"
    app_env: str = "development"
    database_url: str = "sqlite:///./storage/protocolpilot.db"
    redis_url: str | None = None
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000,https://fetachino.github.io"
    storage_dir: str = "./storage"
    data_dir: str = str(DATA_DIR)
    eval_report_path: str = str(REPO_DIR / "docs" / "eval_results.json")
    low_confidence_threshold: float = 0.75
    upload_max_mb: int = 20
    auto_seed: bool = True
    max_audit_limit: int = 500
    rate_limit_per_minute: int = 240
    auth_token_hours: int = 12
    # OCR fallback for image-only PDF pages. Tesseract must be installed.
    tesseract_cmd: str | None = None

    # File storage. If the bucket is set, the S3 adapter is used.
    aws_s3_bucket: str | None = None
    aws_region: str = "us-east-1"

    # LLM provider. Offline is the default and needs no key.
    llm_provider: str = "offline"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    azure_openai_endpoint: str | None = None
    azure_openai_api_key: str | None = None
    azure_openai_deployment: str | None = None
    azure_openai_api_version: str = "2024-10-21"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-3-5-haiku-latest"
    bedrock_model_id: str = "anthropic.claude-3-haiku-20240307-v1:0"

    @property
    def is_postgres(self) -> bool:
        return self.database_url.lower().startswith("postgresql")

    @property
    def storage_path(self) -> Path:
        path = Path(self.storage_dir)
        if not path.is_absolute():
            path = BACKEND_DIR / path
        return path

    @property
    def data_path(self) -> Path:
        path = Path(self.data_dir)
        if not path.is_absolute():
            path = BACKEND_DIR / path
        return path

    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def llm_enabled(self) -> bool:
        provider = self.llm_provider.lower()
        if provider == "offline":
            return False
        if provider == "openai":
            return bool(self.openai_api_key)
        if provider == "azure_openai":
            return bool(self.azure_openai_endpoint and self.azure_openai_api_key and self.azure_openai_deployment)
        if provider == "anthropic":
            return bool(self.anthropic_api_key)
        if provider == "bedrock":
            return True
        return False


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings object."""
    return Settings()
