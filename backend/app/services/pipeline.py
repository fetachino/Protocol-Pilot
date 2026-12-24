"""Ingestion pipeline for base protocols and amendments."""

from __future__ import annotations

import logging
import time

from sqlalchemy.orm import Session

from ..citations import citation_is_valid, normalize_for_match
from ..config import get_settings
from ..models import (
    Amendment,
    Change,
    ChecklistItem,
    Chunk,
    Protocol,
    ProtocolVersion,
    Rule,
    utcnow,
)
from ..observability import RULES_TOTAL, DOCUMENTS_TOTAL, log_stage, record_audit, record_metric
from ..storage import StorageError, get_storage
from ..agents.service import run_agent_huddle
from .amendments import change_stats, detect_changes, summarize_changes
from .checklist import generate_checklist
from .extractor import Extraction, extract_protocol
from .pdf import PdfError, read_pages_with_meta, safe_filename, validate_pdf
from .rag import index_chunks
from .screening import flag_low_confidence_rules
from .serializers import get_active_version

logger = logging.getLogger("protocolpilot.pipeline")


class IngestError(Exception):
    """An ingestion problem with a user-facing message and status code."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def _store_rules(db: Session, protocol: Protocol, version: ProtocolVersion, extraction: Extraction, pages: list[str]) -> tuple[list[Rule], list[dict]]:
    """Save extracted rules and check every citation against the PDF pages."""
    settings = get_settings()
    invalid: list[dict] = []
    rows: list[Rule] = []
    for item in extraction.rules:
        citation_ok = citation_is_valid({"page": item.page, "quote": item.quote}, pages)
        needs_review = item.needs_review or item.confidence < settings.low_confidence_threshold or not citation_ok
        reason = item.review_reason
        confidence = item.confidence
        if not citation_ok:
            reason = "Citation check failed: the quote was not found on the cited page."
            confidence = min(confidence, 0.5)
            invalid.append({"code": item.code, "reason": "quote not found on cited page"})
        row = Rule(
            protocol_id=protocol.id,
            version_id=version.id,
            code=item.code,
            type=item.type,
            subtype=item.subtype,
            text=item.text,
            normalized_text=normalize_for_match(item.text),
            structured=item.structured,
            page=item.page,
            quote=item.quote,
            section=item.section,
            confidence=confidence,
            needs_review=needs_review,
            review_reason=reason if needs_review else None,
        )
        db.add(row)
        rows.append(row)
    db.flush()
    return rows, invalid


def _type_counts(rules: list[Rule]) -> dict:
    counts = {"inclusion": 0, "exclusion": 0, "visit": 0, "endpoint": 0, "safety": 0, "data": 0}
    for rule in rules:
        counts[rule.type] = counts.get(rule.type, 0) + 1
    return counts


def _finish_version(
    db: Session,
    protocol: Protocol,
    version: ProtocolVersion,
    extraction: Extraction,
    pages: list[str],
    extraction_ms: float,
    filename: str,
    started_all: float,
) -> tuple[list[Rule], list[Chunk], list[ChecklistItem], list[dict]]:
    """Store rules, RAG index, checklist, audit events, and stage metrics."""
    rules, invalid = _store_rules(db, protocol, version, extraction, pages)
    valid = len(rules) - len(invalid)
    version.meta = {
        **(version.meta or {}),
        "citation_coverage": round(valid / len(rules), 4) if rules else 0.0,
        "invalid_citations": invalid,
        "extracted_counts": _type_counts(rules),
        "source_filename": filename,
    }
    version.extraction_ms = round(extraction_ms, 2)
    version.tokens = 0
    version.cost_usd = 0.0
    DOCUMENTS_TOTAL.inc()
    RULES_TOTAL.inc(len(rules))
    log_stage("extraction", extraction_ms, protocol_id=protocol.id, version_id=version.id, rules=len(rules), invalid_citations=len(invalid))
    record_metric(db, stage="extraction", latency_ms=extraction_ms, protocol_id=protocol.id, version_id=version.id, meta={"rules": len(rules)})
    record_audit(
        db,
        protocol_id=protocol.id,
        version_id=version.id,
        actor="Backend Developer Agent",
        action="extraction_completed",
        entity_type="protocol_version",
        entity_id=version.id,
        summary=f"Extracted {len(rules)} rules with {valid} valid citations from {version.filename}.",
        details={
            "counts": _type_counts(rules),
            "citation_coverage": version.meta["citation_coverage"],
            "invalid_citations": invalid,
            "ocr_pages": version.meta.get("ocr_pages", []),
        },
        citations=[],
        confidence=version.meta["citation_coverage"],
    )

    started = time.perf_counter()
    chunks = index_chunks(db, protocol.id, version.id, pages)
    rag_ms = (time.perf_counter() - started) * 1000
    log_stage("rag_index", rag_ms, protocol_id=protocol.id, version_id=version.id, chunks=len(chunks))
    record_metric(db, stage="rag_index", latency_ms=rag_ms, protocol_id=protocol.id, version_id=version.id, meta={"chunks": len(chunks)})
    record_audit(
        db,
        protocol_id=protocol.id,
        version_id=version.id,
        actor="Backend Developer Agent",
        action="rag_indexed",
        entity_type="protocol_version",
        entity_id=version.id,
        summary=f"Indexed {len(chunks)} page chunks for retrieval with citations.",
        details={"chunks": len(chunks), "embedding_dim": 384},
        citations=[],
        confidence=1.0,
    )

    started = time.perf_counter()
    checklist = generate_checklist(db, protocol, version)
    checklist_ms = (time.perf_counter() - started) * 1000
    log_stage("checklist", checklist_ms, protocol_id=protocol.id, version_id=version.id, tasks=len(checklist))
    record_metric(db, stage="checklist", latency_ms=checklist_ms, protocol_id=protocol.id, version_id=version.id, meta={"tasks": len(checklist)})
    record_audit(
        db,
        protocol_id=protocol.id,
        version_id=version.id,
        actor="Backend Developer Agent",
        action="checklist_generated",
        entity_type="protocol_version",
        entity_id=version.id,
        summary=f"Generated {len(checklist)} site checklist tasks, each with an owner and a citation.",
        details={"tasks": len(checklist)},
        citations=[],
        confidence=1.0,
    )

    flag_low_confidence_rules(db, protocol, version)
    return rules, chunks, checklist, invalid


def ingest_base_protocol(db: Session, filename: str, data: bytes, is_demo: bool = False) -> Protocol:
    """Validate, extract, index, checklist, and run agents for a base protocol."""
    settings = get_settings()
    started_all = time.perf_counter()
    clean_name = safe_filename(filename)
    try:
        validate_pdf(data, clean_name, settings.upload_max_mb)
        pages, page_meta = read_pages_with_meta(data)
    except PdfError as exc:
        raise IngestError(str(exc), exc.status_code) from exc

    started = time.perf_counter()
    extraction = extract_protocol(pages)
    extraction_ms = (time.perf_counter() - started) * 1000
    if len(extraction.rules) < 3:
        raise IngestError(
            "No protocol rules were found. This demo expects sections such as ELIGIBILITY CRITERIA, STUDY SCHEDULE, SAFETY RULES, and DATA MANAGEMENT RULES.",
            422,
        )

    try:
        stored_path = get_storage().save_pdf(clean_name, data)
        meta = extraction.meta
        protocol = Protocol(
            title=meta["title"],
            protocol_number=meta["protocol_number"],
            sponsor=meta["sponsor"],
            phase=meta["phase"],
            indication=meta["indication"],
            description=meta["description"] or "Synthetic protocol for demo use only.",
            is_demo=is_demo,
        )
        db.add(protocol)
        db.flush()
        version = ProtocolVersion(
            protocol_id=protocol.id,
            version_label=meta["version_label"],
            version_number=max(1, int(meta["version_number"])),
            filename=clean_name,
            stored_path=stored_path,
            source_type="base",
            page_count=len(pages),
            is_active=True,
            meta={"ocr_pages": page_meta.get("ocr_pages", []), "ocr_engine": page_meta.get("ocr_engine")},
        )
        db.add(version)
        db.flush()
        protocol.active_version_id = version.id
        db.flush()

        record_audit(
            db,
            protocol_id=protocol.id,
            version_id=version.id,
            actor="User",
            action="protocol_uploaded",
            entity_type="protocol_version",
            entity_id=version.id,
            summary=f"Uploaded base protocol {protocol.protocol_number} {version.version_label} ({clean_name}).",
            details={"filename": clean_name, "pages": len(pages), "is_demo": is_demo},
            citations=[],
            confidence=1.0,
        )
        _finish_version(db, protocol, version, extraction, pages, extraction_ms, clean_name, started_all)
        run_agent_huddle(db, protocol, version)
        total_ms = (time.perf_counter() - started_all) * 1000
        record_metric(db, stage="pipeline_total", latency_ms=total_ms, protocol_id=protocol.id, version_id=version.id, meta={"source_type": "base"})
        log_stage("pipeline_total", total_ms, protocol_id=protocol.id, version_id=version.id)
        db.commit()
        db.refresh(protocol)
        return protocol
    except StorageError as exc:
        db.rollback()
        raise IngestError(str(exc), 500) from exc
    except IngestError:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


def ingest_amendment(db: Session, protocol_id: int, filename: str, data: bytes) -> tuple[Amendment, Protocol]:
    """Add an amended PDF, diff it with the active version, and switch versions."""
    settings = get_settings()
    started_all = time.perf_counter()
    protocol = db.get(Protocol, protocol_id)
    if protocol is None:
        raise IngestError("Protocol not found.", 404)
    previous = get_active_version(db, protocol)
    if previous is None:
        raise IngestError("This protocol has no active version to amend.", 400)

    clean_name = safe_filename(filename)
    try:
        validate_pdf(data, clean_name, settings.upload_max_mb)
        pages, page_meta = read_pages_with_meta(data)
    except PdfError as exc:
        raise IngestError(str(exc), exc.status_code) from exc

    started = time.perf_counter()
    extraction = extract_protocol(pages)
    extraction_ms = (time.perf_counter() - started) * 1000
    if len(extraction.rules) < 3:
        raise IngestError(
            "No protocol rules were found in this amendment. Check that the PDF has readable protocol sections.",
            422,
        )

    try:
        stored_path = get_storage().save_pdf(clean_name, data)
        max_number = max(version.version_number for version in db.query(ProtocolVersion).filter(ProtocolVersion.protocol_id == protocol.id).all())
        meta = extraction.meta
        version = ProtocolVersion(
            protocol_id=protocol.id,
            version_label=meta["version_label"],
            version_number=max_number + 1,
            filename=clean_name,
            stored_path=stored_path,
            source_type="amendment",
            page_count=len(pages),
            is_active=False,
            meta={"ocr_pages": page_meta.get("ocr_pages", []), "ocr_engine": page_meta.get("ocr_engine")},
        )
        db.add(version)
        db.flush()
        record_audit(
            db,
            protocol_id=protocol.id,
            version_id=version.id,
            actor="User",
            action="amendment_uploaded",
            entity_type="protocol_version",
            entity_id=version.id,
            summary=f"Uploaded amendment {version.version_label} ({clean_name}) against {previous.version_label}.",
            details={"filename": clean_name, "pages": len(pages), "from_version_id": previous.id},
            citations=[],
            confidence=1.0,
        )
        new_rules, _chunks, _checklist, _invalid = _finish_version(db, protocol, version, extraction, pages, extraction_ms, clean_name, started_all)

        old_rules = db.query(Rule).filter(Rule.version_id == previous.id).order_by(Rule.id).all()
        started_diff = time.perf_counter()
        changes = detect_changes(old_rules, new_rules)
        stats = change_stats(changes)
        diff_ms = (time.perf_counter() - started_diff) * 1000
        summary = summarize_changes(stats)
        amendment = Amendment(
            protocol_id=protocol.id,
            from_version_id=previous.id,
            to_version_id=version.id,
            filename=clean_name,
            summary=summary,
            stats=stats,
        )
        db.add(amendment)
        db.flush()
        for change in changes:
            db.add(Change(amendment_id=amendment.id, **change))
        db.flush()
        record_audit(
            db,
            protocol_id=protocol.id,
            version_id=version.id,
            actor="Backend Developer Agent",
            action="amendment_diffed",
            entity_type="amendment",
            entity_id=amendment.id,
            summary=f"{version.version_label}: {summary}",
            details={"stats": stats, "from_version_id": previous.id, "to_version_id": version.id},
            citations=[],
            confidence=0.95,
        )
        record_metric(db, stage="amendment_diff", latency_ms=diff_ms, protocol_id=protocol.id, version_id=version.id, meta=stats)
        log_stage("amendment_diff", diff_ms, protocol_id=protocol.id, amendment_id=amendment.id, **stats)

        previous.is_active = False
        version.is_active = True
        protocol.active_version_id = version.id
        db.flush()

        run_agent_huddle(db, protocol, version)
        total_ms = (time.perf_counter() - started_all) * 1000
        record_metric(db, stage="pipeline_total", latency_ms=total_ms, protocol_id=protocol.id, version_id=version.id, meta={"source_type": "amendment"})
        log_stage("pipeline_total", total_ms, protocol_id=protocol.id, version_id=version.id)
        db.commit()
        db.refresh(amendment)
        db.refresh(protocol)
        return amendment, protocol
    except StorageError as exc:
        db.rollback()
        raise IngestError(str(exc), 500) from exc
    except IngestError:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
