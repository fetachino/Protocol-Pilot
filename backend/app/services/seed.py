"""Seed and reset the demo database from bundled synthetic files."""

from __future__ import annotations

import json
import logging

from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import (
    AgentMessage,
    AgentRun,
    Amendment,
    AuditEvent,
    Change,
    ChecklistItem,
    Chunk,
    LLMCall,
    MetricEvent,
    Patient,
    Protocol,
    ProtocolVersion,
    ReviewItem,
    Rule,
    Screening,
)
from .pipeline import ingest_amendment, ingest_base_protocol
from .screening import screen_all
from .serializers import get_active_version

logger = logging.getLogger("protocolpilot.seed")

DELETE_ORDER = [
    Change,
    Amendment,
    AgentMessage,
    AgentRun,
    LLMCall,
    AuditEvent,
    MetricEvent,
    ReviewItem,
    Screening,
    ChecklistItem,
    Chunk,
    Rule,
    ProtocolVersion,
    Protocol,
    Patient,
]


def reset_all_data(db: Session) -> None:
    """Delete every demo row. Used by the demo reset endpoint and tests."""
    for model in DELETE_ORDER:
        db.query(model).delete(synchronize_session=False)
    db.commit()


def seed_demo_data(db: Session) -> list[Protocol]:
    """Ingest every synthetic base and amendment, then screen all patients."""
    if db.query(Protocol).count() > 0:
        return []

    settings = get_settings()
    data_dir = settings.data_path
    protocols_dir = data_dir / "protocols"

    if db.query(Patient).count() == 0:
        patients = json.loads((data_dir / "patients.json").read_text(encoding="utf-8"))
        for item in patients:
            db.add(
                Patient(
                    subject_code=item["subject_code"],
                    age=item["age"],
                    sex=item["sex"],
                    summary=item["summary"],
                    attributes=item["attributes"],
                )
            )
        db.commit()

    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    seeded: list[Protocol] = []
    for entry in manifest:
        base_file = entry["base_file"]
        amend_file = entry["amendment_file"]
        base_bytes = (protocols_dir / base_file).read_bytes()
        protocol = ingest_base_protocol(db, base_file, base_bytes, is_demo=True)
        amend_bytes = (protocols_dir / amend_file).read_bytes()
        ingest_amendment(db, protocol.id, amend_file, amend_bytes)
        version = get_active_version(db, protocol)
        if version is not None:
            screen_all(db, protocol, version, actor="Seed Demo")
            db.commit()
        seeded.append(protocol)
        logger.info(
            "demo_protocol_seeded",
            extra={"protocol_number": protocol.protocol_number, "protocol_id": protocol.id, "active_version_id": protocol.active_version_id},
        )
    return seeded


def reset_and_seed(db: Session) -> list[Protocol]:
    """Clear all data and seed again."""
    reset_all_data(db)
    return seed_demo_data(db)
