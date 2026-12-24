"""Turn database rows into the JSON shapes in docs/API.md."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from ..agents.roster import AGENTS
from ..config import get_settings
from ..models import (
    AgentMessage,
    AgentRun,
    Amendment,
    AuditEvent,
    Change,
    ChecklistItem,
    MetricEvent,
    Patient,
    Protocol,
    ProtocolVersion,
    ReviewItem,
    Rule,
    Screening,
)
from ..observability import iso


# ---------------------------------------------------------------------------
# Basic serializers
# ---------------------------------------------------------------------------

def serialize_rule(rule: Rule) -> dict:
    return {
        "id": rule.id,
        "code": rule.code,
        "type": rule.type,
        "subtype": rule.subtype,
        "text": rule.text,
        "structured": rule.structured,
        "page": rule.page,
        "quote": rule.quote,
        "section": rule.section,
        "confidence": round(rule.confidence, 2),
        "needs_review": bool(rule.needs_review),
        "review_reason": rule.review_reason,
    }


def serialize_checklist_item(item: ChecklistItem) -> dict:
    return {
        "id": item.id,
        "title": item.title,
        "description": item.description,
        "category": item.category,
        "owner_role": item.owner_role,
        "timing": item.timing,
        "priority": item.priority,
        "source_code": item.source_code,
        "page": item.page,
        "quote": item.quote,
        "status": item.status,
        "done_at": iso(item.done_at),
    }


def serialize_patient(patient: Patient) -> dict:
    return {
        "id": patient.id,
        "subject_code": patient.subject_code,
        "age": patient.age,
        "sex": patient.sex,
        "summary": patient.summary,
        "attributes": patient.attributes or {},
    }


def serialize_screening(screening: Screening) -> dict:
    return {
        "id": screening.id,
        "status": screening.status,
        "confidence": round(screening.confidence, 2),
        "summary": screening.summary,
        "checks": screening.checks or [],
        "created_at": iso(screening.created_at),
    }


def serialize_patient_summary(patient: Patient, screening: Screening | None) -> dict:
    return {
        "patient": serialize_patient(patient),
        "screening": serialize_screening(screening) if screening is not None else None,
    }


def serialize_review(review: ReviewItem) -> dict:
    return {
        "id": review.id,
        "protocol_id": review.protocol_id,
        "version_id": review.version_id,
        "kind": review.kind,
        "ref_id": review.ref_id,
        "title": review.title,
        "reason": review.reason,
        "confidence": round(review.confidence, 2),
        "status": review.status,
        "decision": review.decision,
        "reviewer": review.reviewer,
        "note": review.note,
        "created_at": iso(review.created_at),
        "resolved_at": iso(review.resolved_at),
    }


def serialize_change(change: Change) -> dict:
    return {
        "id": change.id,
        "change_type": change.change_type,
        "rule_type": change.rule_type,
        "title": change.title,
        "old_text": change.old_text,
        "new_text": change.new_text,
        "old_page": change.old_page,
        "new_page": change.new_page,
        "old_quote": change.old_quote,
        "new_quote": change.new_quote,
        "fields_changed": change.fields_changed or [],
        "significance": change.significance,
        "confidence": round(change.confidence, 2),
    }


def serialize_agent_message(message: AgentMessage) -> dict:
    return {
        "id": message.id,
        "seq": message.seq,
        "from_agent": message.from_agent,
        "to_agent": message.to_agent,
        "kind": message.kind,
        "subject": message.subject,
        "body": message.body,
        "structured": message.structured or {},
        "citations": message.citations or [],
        "confidence": round(message.confidence, 2),
        "created_at": iso(message.created_at),
    }


def serialize_agent_run(run: AgentRun, messages: list[AgentMessage] | None = None) -> dict:
    if messages is None:
        messages = []
    return {
        "id": run.id,
        "protocol_id": run.protocol_id,
        "version_id": run.version_id,
        "run_type": run.run_type,
        "status": run.status,
        "started_at": iso(run.started_at),
        "finished_at": iso(run.finished_at),
        "latency_ms": round(run.latency_ms, 2),
        "tokens": run.tokens,
        "cost_usd": round(run.cost_usd, 6),
        "summary": run.summary,
        "messages": [serialize_agent_message(message) for message in messages],
    }


def serialize_audit_event(event: AuditEvent) -> dict:
    return {
        "id": event.id,
        "protocol_id": event.protocol_id,
        "version_id": event.version_id,
        "actor": event.actor,
        "action": event.action,
        "entity_type": event.entity_type,
        "entity_id": event.entity_id,
        "summary": event.summary,
        "details": event.details or {},
        "citations": event.citations or [],
        "confidence": round(event.confidence, 2),
        "created_at": iso(event.created_at),
    }


def serialize_version(version: ProtocolVersion) -> dict:
    return {
        "id": version.id,
        "version_label": version.version_label,
        "version_number": version.version_number,
        "filename": version.filename,
        "source_type": version.source_type,
        "page_count": version.page_count,
        "uploaded_at": iso(version.uploaded_at),
        "is_active": bool(version.is_active),
        "extraction_ms": round(version.extraction_ms, 2),
        "tokens": version.tokens,
        "cost_usd": round(version.cost_usd, 6),
    }


def serialize_amendment(db: Session, amendment: Amendment, include_changes: bool = True) -> dict:
    from_version = db.get(ProtocolVersion, amendment.from_version_id)
    to_version = db.get(ProtocolVersion, amendment.to_version_id)
    data = {
        "id": amendment.id,
        "protocol_id": amendment.protocol_id,
        "from_version": {"id": from_version.id, "version_label": from_version.version_label} if from_version else None,
        "to_version": {"id": to_version.id, "version_label": to_version.version_label} if to_version else None,
        "filename": amendment.filename,
        "summary": amendment.summary,
        "stats": amendment.stats or {},
        "created_at": iso(amendment.created_at),
    }
    if include_changes:
        changes = db.query(Change).filter(Change.amendment_id == amendment.id).order_by(Change.id).all()
        data["changes"] = [serialize_change(change) for change in changes]
    return data


# ---------------------------------------------------------------------------
# Protocol aggregates
# ---------------------------------------------------------------------------

def get_active_version(db: Session, protocol: Protocol) -> ProtocolVersion | None:
    if protocol.active_version_id:
        version = db.get(ProtocolVersion, protocol.active_version_id)
        if version is not None:
            return version
    return (
        db.query(ProtocolVersion)
        .filter(ProtocolVersion.protocol_id == protocol.id)
        .order_by(ProtocolVersion.version_number.desc())
        .first()
    )


def latest_amendment(db: Session, protocol_id: int) -> Amendment | None:
    return db.query(Amendment).filter(Amendment.protocol_id == protocol_id).order_by(Amendment.id.desc()).first()


def latest_agent_run(db: Session, protocol_id: int, version_id: int | None = None) -> AgentRun | None:
    query = db.query(AgentRun).filter(AgentRun.protocol_id == protocol_id)
    if version_id is not None:
        query = query.filter(AgentRun.version_id == version_id)
    return query.order_by(AgentRun.id.desc()).first()


def run_messages(db: Session, run_id: int) -> list[AgentMessage]:
    return db.query(AgentMessage).filter(AgentMessage.run_id == run_id).order_by(AgentMessage.seq).all()


def compute_counts(db: Session, protocol: Protocol, version: ProtocolVersion | None) -> dict:
    """Count everything the UI and dashboard need for one active version."""
    counts = {
        "rules_total": 0,
        "eligibility": 0,
        "inclusion": 0,
        "exclusion": 0,
        "visits": 0,
        "endpoints": 0,
        "safety": 0,
        "data": 0,
        "checklist_total": 0,
        "checklist_open": 0,
        "patients_total": db.query(Patient).count(),
        "eligible": 0,
        "ineligible": 0,
        "needs_review": 0,
        "not_screened": 0,
        "open_reviews": 0,
        "changes": 0,
        "citation_coverage": 0.0,
    }
    if version is None:
        counts["not_screened"] = counts["patients_total"]
        return counts

    rules = db.query(Rule).filter(Rule.version_id == version.id).all()
    counts["rules_total"] = len(rules)
    for rule in rules:
        if rule.type in ("inclusion", "exclusion"):
            counts["eligibility"] += 1
            counts[rule.type] += 1
        elif rule.type == "visit":
            counts["visits"] += 1
        elif rule.type == "endpoint":
            counts["endpoints"] += 1
        elif rule.type == "safety":
            counts["safety"] += 1
        elif rule.type == "data":
            counts["data"] += 1
    if rules:
        valid = sum(1 for rule in rules if rule.page >= 1 and rule.quote)
        counts["citation_coverage"] = round(valid / len(rules), 4)

    checklist = db.query(ChecklistItem).filter(ChecklistItem.version_id == version.id).all()
    counts["checklist_total"] = len(checklist)
    counts["checklist_open"] = sum(1 for item in checklist if item.status != "done")

    screenings = db.query(Screening).filter(Screening.version_id == version.id).all()
    latest_by_patient: dict[int, Screening] = {}
    for row in screenings:
        previous = latest_by_patient.get(row.patient_id)
        if previous is None or row.id > previous.id:
            latest_by_patient[row.patient_id] = row
    for row in latest_by_patient.values():
        counts[row.status] = counts.get(row.status, 0) + 1
    counts["not_screened"] = max(0, counts["patients_total"] - len(latest_by_patient))
    counts["open_reviews"] = (
        db.query(ReviewItem)
        .filter(ReviewItem.protocol_id == protocol.id, ReviewItem.version_id == version.id, ReviewItem.status == "open")
        .count()
    )
    amendment = latest_amendment(db, protocol.id)
    if amendment is not None:
        counts["changes"] = int((amendment.stats or {}).get("total", 0))
    return counts


def serialize_protocol_summary(db: Session, protocol: Protocol) -> dict:
    version = get_active_version(db, protocol)
    return {
        "id": protocol.id,
        "title": protocol.title,
        "protocol_number": protocol.protocol_number,
        "sponsor": protocol.sponsor,
        "phase": protocol.phase,
        "indication": protocol.indication,
        "description": protocol.description,
        "active_version_id": version.id if version else None,
        "version_label": version.version_label if version else "",
        "created_at": iso(protocol.created_at),
        "counts": compute_counts(db, protocol, version),
        "is_demo": bool(protocol.is_demo),
    }


def serialize_protocol_detail(db: Session, protocol: Protocol) -> dict:
    version = get_active_version(db, protocol)
    rules: list[Rule] = []
    checklist: list[ChecklistItem] = []
    patients_data: list[dict] = []
    latest_amendment_data = None
    latest_run_data = None

    if version is not None:
        rules = (
            db.query(Rule)
            .filter(Rule.version_id == version.id)
            .order_by(Rule.page, Rule.id)
            .all()
        )
        checklist = (
            db.query(ChecklistItem)
            .filter(ChecklistItem.version_id == version.id)
            .order_by(ChecklistItem.id)
            .all()
        )
        patients = db.query(Patient).order_by(Patient.subject_code).all()
        screenings = db.query(Screening).filter(Screening.version_id == version.id).order_by(Screening.id).all()
        by_patient: dict[int, Screening] = {}
        for row in screenings:
            by_patient[row.patient_id] = row
        patients_data = [serialize_patient_summary(patient, by_patient.get(patient.id)) for patient in patients]

        amendment = latest_amendment(db, protocol.id)
        if amendment is not None:
            latest_amendment_data = serialize_amendment(db, amendment, include_changes=True)

        run = latest_agent_run(db, protocol.id, version.id)
        if run is not None:
            latest_run_data = serialize_agent_run(run, run_messages(db, run.id))

    return {
        "id": protocol.id,
        "title": protocol.title,
        "protocol_number": protocol.protocol_number,
        "sponsor": protocol.sponsor,
        "phase": protocol.phase,
        "indication": protocol.indication,
        "description": protocol.description,
        "created_at": iso(protocol.created_at),
        "is_demo": bool(protocol.is_demo),
        "active_version": serialize_version(version) if version else None,
        "counts": compute_counts(db, protocol, version),
        "rules": [serialize_rule(rule) for rule in rules],
        "checklist": [serialize_checklist_item(item) for item in checklist],
        "patients": patients_data,
        "latest_amendment": latest_amendment_data,
        "latest_agent_run": latest_run_data,
    }


def serialize_run_with_messages(db: Session, run: AgentRun) -> dict:
    return serialize_agent_run(run, run_messages(db, run.id))


# ---------------------------------------------------------------------------
# Evaluation and metrics
# ---------------------------------------------------------------------------

def load_evaluation() -> dict | None:
    path = Path(get_settings().eval_report_path)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def evaluation_summary(report: dict | None) -> dict | None:
    if not report:
        return None
    overall_candidates = [
        report.get("eligibility", {}).get("accuracy"),
        report.get("citation", {}).get("accuracy"),
        report.get("visits", {}).get("accuracy"),
        report.get("amendments", {}).get("f1"),
    ]
    numeric = [value for value in overall_candidates if isinstance(value, (int, float))]
    overall = round(sum(numeric) / len(numeric), 4) if numeric else None
    return {
        "overall_score": overall,
        "eligibility_accuracy": report.get("eligibility", {}).get("accuracy"),
        "citation_accuracy": report.get("citation", {}).get("accuracy"),
        "visit_accuracy": report.get("visits", {}).get("accuracy"),
        "amendment_change_f1": report.get("amendments", {}).get("f1"),
        "amendment_exact_match": report.get("amendments", {}).get("exact_match_accuracy"),
        "test_pass_rate": report.get("tests", {}).get("pass_rate"),
        "test_coverage": report.get("tests", {}).get("coverage"),
        "cost_per_document_usd": report.get("cost", {}).get("per_document_usd"),
        "median_latency_ms": report.get("latency_ms", {}).get("median"),
        "generated_at": report.get("generated_at"),
    }


def dashboard_data(db: Session) -> dict:
    protocols = db.query(Protocol).order_by(Protocol.created_at.desc(), Protocol.id.desc()).all()
    summaries = [serialize_protocol_summary(db, protocol) for protocol in protocols]
    open_reviews = 0
    total_rules = 0
    eligible = 0
    needs_review = 0
    for summary in summaries:
        open_reviews += summary["counts"]["open_reviews"]
        total_rules += summary["counts"]["rules_total"]
        eligible += summary["counts"]["eligible"]
        needs_review += summary["counts"]["needs_review"]

    latest_run = db.query(AgentRun).order_by(AgentRun.id.desc()).first()
    latest_messages = [serialize_agent_message(message) for message in run_messages(db, latest_run.id)] if latest_run else []
    report = load_evaluation()
    return {
        "stats": {
            "protocols": len(protocols),
            "active_versions": sum(1 for summary in summaries if summary["active_version_id"]),
            "rules": total_rules,
            "open_reviews": open_reviews,
            "patients": db.query(Patient).count(),
            "eligible": eligible,
            "needs_review": needs_review,
            "amendments": db.query(Amendment).count(),
        },
        "recent_protocols": summaries,
        "agents": AGENTS,
        "latest_messages": latest_messages,
        "latest_run": serialize_agent_run(latest_run, run_messages(db, latest_run.id)) if latest_run else None,
        "evaluation": evaluation_summary(report),
        "video_url": "demo/protocolpilot-demo.mp4",
    }


def metrics_data(db: Session) -> dict:
    versions = db.query(ProtocolVersion).all()
    rules = db.query(Rule).all()
    total_rules = len(rules)
    valid_rules = sum(1 for rule in rules if rule.page >= 1 and rule.quote)
    pipeline_metrics = [row.latency_ms for row in db.query(MetricEvent).filter(MetricEvent.stage == "pipeline_total").all()]
    pipeline_metrics_sorted = sorted(pipeline_metrics)

    def percentile(values: list[float], pct: float) -> float:
        if not values:
            return 0.0
        index = min(len(values) - 1, max(0, int(round((pct / 100) * (len(values) - 1)))))
        return round(values[index], 2)

    total_tokens = sum((row.tokens or 0) for row in db.query(AgentRun).all())
    total_cost = sum((row.cost_usd or 0.0) for row in db.query(AgentRun).all())
    total_cost += sum((row.cost_usd or 0.0) for row in db.query(MetricEvent).all())
    report = load_evaluation()
    return {
        "documents_processed": len(versions),
        "total_rules": total_rules,
        "citation_coverage": round(valid_rules / total_rules, 4) if total_rules else 0.0,
        "median_pipeline_latency_ms": percentile(pipeline_metrics_sorted, 50),
        "p95_pipeline_latency_ms": percentile(pipeline_metrics_sorted, 95),
        "cost_per_document_usd": round(total_cost / len(versions), 6) if versions else 0.0,
        "total_tokens": total_tokens,
        "total_cost_usd": round(total_cost, 6),
        "evaluation": evaluation_summary(report),
    }
