"""Audit logging, metric rows, and Prometheus counters."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from prometheus_client import Counter, Histogram, generate_latest
from sqlalchemy.orm import Session

from .models import AuditEvent, MetricEvent
from .queue import get_event_queue

logger = logging.getLogger("protocolpilot.observability")

REQUEST_COUNT = Counter(
    "protocolpilot_requests_total",
    "HTTP requests handled by the API.",
    ["method", "status"],
)
REQUEST_LATENCY = Histogram(
    "protocolpilot_request_latency_ms",
    "HTTP request latency in milliseconds.",
    buckets=[10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000],
)
DOCUMENTS_TOTAL = Counter("protocolpilot_documents_total", "Protocol PDF versions ingested.")
RULES_TOTAL = Counter("protocolpilot_rules_total", "Rules extracted from protocols.")
TOKENS_TOTAL = Counter("protocolpilot_tokens_total", "LLM tokens used.")
COST_TOTAL = Counter("protocolpilot_cost_usd_total", "LLM cost in US dollars.")


def record_audit(
    db: Session,
    *,
    protocol_id: int | None,
    version_id: int | None,
    actor: str,
    action: str,
    entity_type: str = "",
    entity_id: int | None = None,
    summary: str = "",
    details: dict | None = None,
    citations: list | None = None,
    confidence: float = 1.0,
) -> AuditEvent:
    """Add one audit row and publish a copy for the event worker."""
    event = AuditEvent(
        protocol_id=protocol_id,
        version_id=version_id,
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary,
        details=details or {},
        citations=citations or [],
        confidence=confidence,
    )
    db.add(event)
    db.flush()
    get_event_queue().publish(
        {
            "type": "audit_event",
            "audit_id": event.id,
            "protocol_id": protocol_id,
            "action": action,
            "actor": actor,
            "summary": summary,
        }
    )
    return event


def record_metric(
    db: Session,
    *,
    stage: str,
    latency_ms: float,
    protocol_id: int | None = None,
    version_id: int | None = None,
    tokens_in: int = 0,
    tokens_out: int = 0,
    cost_usd: float = 0.0,
    meta: dict | None = None,
) -> MetricEvent:
    """Store one stage timing and cost row."""
    event = MetricEvent(
        protocol_id=protocol_id,
        version_id=version_id,
        stage=stage,
        latency_ms=round(float(latency_ms), 2),
        tokens_in=int(tokens_in),
        tokens_out=int(tokens_out),
        cost_usd=round(float(cost_usd), 6),
        meta=meta or {},
    )
    db.add(event)
    db.flush()
    if tokens_in or tokens_out:
        TOKENS_TOTAL.inc(tokens_in + tokens_out)
    if cost_usd:
        COST_TOTAL.inc(cost_usd)
    return event


def log_stage(stage: str, latency_ms: float, **fields) -> None:
    """Write one structured pipeline log line."""
    logger.info(
        "pipeline_stage",
        extra={"stage": stage, "latency_ms": round(float(latency_ms), 2), **fields},
    )


def prometheus_text() -> bytes:
    """Return Prometheus text exposition format."""
    return generate_latest()


def iso(value: datetime | None) -> str | None:
    """Format a datetime as UTC ISO text."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
