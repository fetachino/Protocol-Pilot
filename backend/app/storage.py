"""PDF file storage: local disk by default, AWS S3 when configured."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from .config import get_settings

logger = logging.getLogger("protocolpilot.storage")


class StorageError(RuntimeError):
    """Raised when a file cannot be stored."""


class LocalStorage:
    """Store uploads under backend/storage/uploads with random names."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir / "uploads"
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save_pdf(self, filename: str, data: bytes) -> str:
        safe_stem = "".join(ch for ch in Path(filename).stem if ch.isalnum() or ch in "-_")[:40] or "protocol"
        target = self.base_dir / f"{safe_stem}-{uuid.uuid4().hex[:12]}.pdf"
        try:
            target.write_bytes(data)
        except OSError as exc:  # pragma: no cover - disk failure path
            raise StorageError(f"Could not save PDF: {exc}") from exc
        return str(target)


class S3Storage:
    """Store uploads in an S3 bucket with server-side encryption."""

    def __init__(self, bucket: str, region: str) -> None:
        self.bucket = bucket
        self.region = region
        self._client = None

    def _get_client(self):
        if self._client is None:
            import boto3

            self._client = boto3.client("s3", region_name=self.region)
        return self._client

    def save_pdf(self, filename: str, data: bytes) -> str:
        key = f"protocols/{uuid.uuid4().hex}.pdf"
        try:
            self._get_client().put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType="application/pdf",
                ServerSideEncryption="AES256",
            )
        except Exception as exc:  # pragma: no cover - needs AWS credentials
            raise StorageError(f"Could not upload PDF to S3: {exc}") from exc
        logger.info("pdf_saved_to_s3", extra={"bucket": self.bucket, "key": key})
        return f"s3://{self.bucket}/{key}"


def get_storage():
    """Pick S3 when a bucket is set, else local disk."""
    settings = get_settings()
    if settings.aws_s3_bucket:
        return S3Storage(settings.aws_s3_bucket, settings.aws_region)
    return LocalStorage(settings.storage_path)
