"""Run the six-agent graph, save messages, and write audit events."""

from __future__ import annotations

import time

from sqlalchemy.orm import Session

from ..citations import citation_from_rule
from ..config import get_settings
from ..models import AgentMessage, AgentRun, Amendment, Chunk, ChecklistItem, Protocol, ProtocolVersion, Rule, utcnow
from ..observability import record_audit, record_metric
from .graph import run_agent_graph
from .roster import agent_name


def build_context(db: Session, protocol: Protocol, version: ProtocolVersion) -> dict:
    """Collect the facts each agent needs for one protocol version."""
    settings = get_settings()
    rules = db.query(Rule).filter(Rule.version_id == version.id).order_by(Rule.page, Rule.id).all()
    counts = {
        "total": len(rules),
        "inclusion": 0,
        "exclusion": 0,
        "visits": 0,
        "endpoints": 0,
        "safety": 0,
        "data": 0,
        "checklist": db.query(ChecklistItem).filter(ChecklistItem.version_id == version.id).count(),
        "chunks": db.query(Chunk).filter(Chunk.version_id == version.id).count(),
    }
    type_keys = {"inclusion": "inclusion", "exclusion": "exclusion", "visit": "visits", "endpoint": "endpoints", "safety": "safety", "data": "data"}
    low_confidence: list[dict] = []
    rule_citations: dict[str, dict] = {}
    for rule in rules:
        key = type_keys.get(rule.type)
        if key:
            counts[key] += 1
        if rule.type not in rule_citations:
            rule_citations[rule.type] = citation_from_rule(rule)
        if rule.needs_review or rule.confidence < settings.low_confidence_threshold:
            low_confidence.append(
                {
                    "code": rule.code,
                    "text": rule.text,
                    "confidence": round(rule.confidence, 2),
                    "page": rule.page,
                    "section": rule.section,
                    "reason": rule.review_reason or "This rule scored below the confidence threshold.",
                    "citation": citation_from_rule(rule),
                }
            )
    amendment = (
        db.query(Amendment)
        .filter(Amendment.to_version_id == version.id)
        .order_by(Amendment.id.desc())
        .first()
    )
    meta = version.meta or {}
    return {
        "protocol_number": protocol.protocol_number,
        "title": protocol.title,
        "indication": protocol.indication,
        "version_label": version.version_label,
        "is_amendment": version.source_type == "amendment",
        "counts": counts,
        "low_confidence": low_confidence,
        "invalid_citations": meta.get("invalid_citations", []),
        "citation_coverage": meta.get("citation_coverage", 1.0),
        "rule_citations": rule_citations,
        "change_stats": amendment.stats if amendment is not None else None,
    }


def _summary_for(messages: list[dict], compliance: dict) -> str:
    kinds = {message["kind"] for message in messages}
    decision = (compliance or {}).get("decision")
    if decision == "blocked":
        return "Compliance blocked the version because some rules lack a valid citation."
    if "fix" in kinds:
        return "QA raised a human review gate, Backend applied the fix, and Compliance approved with conditions."
    if decision == "approved_with_conditions":
        return "All six agents completed the huddle. Compliance approved with conditions and flagged items for human review."
    return "All six agents approved: every rule has a valid citation and no low confidence items were found."


def run_agent_huddle(db: Session, protocol: Protocol, version: ProtocolVersion, run_type: str = "protocol_huddle") -> AgentRun:
    """Run the graph and store the run, messages, audit rows, and timing."""
    started = time.perf_counter()
    context = build_context(db, protocol, version)
    result = run_agent_graph(context)
    raw_messages: list[dict] = result.get("messages", [])
    compliance: dict = result.get("compliance", {}) or {}
    finished = utcnow()
    latency_ms = (time.perf_counter() - started) * 1000

    run = AgentRun(
        protocol_id=protocol.id,
        version_id=version.id,
        run_type=run_type,
        status="completed",
        finished_at=finished,
        latency_ms=round(latency_ms, 2),
        tokens=0,
        cost_usd=0.0,
        summary=_summary_for(raw_messages, compliance),
    )
    db.add(run)
    db.flush()

    stored: list[AgentMessage] = []
    for seq, raw in enumerate(raw_messages, start=1):
        message = AgentMessage(
            run_id=run.id,
            protocol_id=protocol.id,
            version_id=version.id,
            seq=seq,
            from_agent=raw["from_agent"],
            to_agent=raw["to_agent"],
            kind=raw["kind"],
            subject=raw["subject"],
            body=raw["body"],
            structured=raw.get("structured", {}),
            citations=raw.get("citations", []),
            confidence=raw.get("confidence", 0.9),
        )
        db.add(message)
        stored.append(message)
    db.flush()

    record_audit(
        db,
        protocol_id=protocol.id,
        version_id=version.id,
        actor="ProtocolPilot Orchestrator",
        action="agent_run_completed",
        entity_type="agent_run",
        entity_id=run.id,
        summary=run.summary,
        details={"run_id": run.id, "messages": len(stored), "fix_applied": bool(result.get("fix_applied")), "latency_ms": round(latency_ms, 2)},
        citations=[],
        confidence=1.0,
    )
    for message in stored:
        if message.kind in ("disagreement", "fix", "approval", "flag", "decision"):
            record_audit(
                db,
                protocol_id=protocol.id,
                version_id=version.id,
                actor=agent_name(message.from_agent),
                action="agent_message",
                entity_type="agent_message",
                entity_id=message.id,
                summary=f"{agent_name(message.from_agent)} → {agent_name(message.to_agent)}: {message.subject}",
                details={"kind": message.kind, "to_agent": message.to_agent, "structured": message.structured},
                citations=message.citations or [],
                confidence=message.confidence,
            )

    last_compliance = next((message for message in reversed(stored) if message.from_agent == "compliance_auditor" and message.kind in ("approval", "flag")), None)
    record_audit(
        db,
        protocol_id=protocol.id,
        version_id=version.id,
        actor="Compliance and Audit Agent",
        action="compliance_decision",
        entity_type="protocol_version",
        entity_id=version.id,
        summary=last_compliance.subject if last_compliance else "Compliance decision recorded.",
        details={
            "decision": compliance.get("decision"),
            "citation_coverage": compliance.get("citation_coverage"),
            "conditions": compliance.get("conditions", []),
            "run_id": run.id,
        },
        citations=last_compliance.citations if last_compliance else [],
        confidence=last_compliance.confidence if last_compliance else 0.95,
    )
    record_metric(
        db,
        stage="agent_huddle",
        latency_ms=latency_ms,
        protocol_id=protocol.id,
        version_id=version.id,
        meta={"run_id": run.id, "messages": len(stored), "fix_applied": bool(result.get("fix_applied"))},
    )
    db.flush()
    return run
