"""ProtocolPilot MCP tool server.

Run from the backend folder with the official MCP Python SDK:

    python -m app.mcp_server

The server exposes read-only ProtocolPilot tools over stdio so other MCP
clients can list protocols, read cited rules, ask protocol questions, and read
the checklist and evaluation summary. All data is synthetic.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from sqlalchemy.orm import Session

from .db import SessionLocal
from .models import Protocol, Rule
from .services.rag import answer_question
from .services.seed import reset_and_seed
from .services.serializers import (
    evaluation_summary,
    get_active_version,
    load_evaluation,
    serialize_checklist_item,
    serialize_protocol_summary,
    serialize_rule,
)

RULE_TYPES = ("inclusion", "exclusion", "visit", "endpoint", "safety", "data")

mcp = FastMCP(
    "ProtocolPilot",
    instructions=(
        "Read-only clinical trial protocol tools on synthetic data. "
        "Every rule and answer keeps its page citation. This is not a medical device."
    ),
)


def _protocol_or_error(db: Session, protocol_id: int) -> Protocol:
    protocol = db.get(Protocol, protocol_id)
    if protocol is None:
        raise ValueError(f"Protocol {protocol_id} was not found.")
    return protocol


@mcp.tool()
def list_protocols() -> dict:
    """List the synthetic protocols with active-version counts and status."""
    with SessionLocal() as db:
        if db.query(Protocol).count() == 0:
            reset_and_seed(db)
        protocols = db.query(Protocol).order_by(Protocol.created_at.desc(), Protocol.id.desc()).all()
        return {
            "protocols": [serialize_protocol_summary(db, protocol) for protocol in protocols],
            "note": "All data is synthetic. No real patient data.",
        }


@mcp.tool()
def get_protocol_rules(protocol_id: int, rule_type: str | None = None) -> dict:
    """Return cited rules for a protocol. Optional rule_type: inclusion, exclusion, visit, endpoint, safety, or data."""
    with SessionLocal() as db:
        protocol = _protocol_or_error(db, protocol_id)
        version = get_active_version(db, protocol)
        if version is None:
            return {"protocol_id": protocol_id, "rules": []}
        if rule_type is not None and rule_type not in RULE_TYPES:
            raise ValueError(f"Unknown rule type. Use one of: {', '.join(RULE_TYPES)}.")
        query = db.query(Rule).filter(Rule.version_id == version.id)
        if rule_type is not None:
            query = query.filter(Rule.type == rule_type)
        rules = query.order_by(Rule.page, Rule.id).all()
        return {
            "protocol_id": protocol_id,
            "protocol_number": protocol.protocol_number,
            "version_label": version.version_label,
            "rules": [serialize_rule(rule) for rule in rules],
        }


@mcp.tool()
def ask_protocol(protocol_id: int, question: str, top_k: int = 4) -> dict:
    """Ask a cited question about a protocol using the local RAG index."""
    if len(question.strip()) < 2:
        raise ValueError("Ask a question with at least 2 characters.")
    with SessionLocal() as db:
        protocol = _protocol_or_error(db, protocol_id)
        version = get_active_version(db, protocol)
        if version is None:
            raise ValueError("This protocol has no active version.")
        result = answer_question(db, protocol, version, question.strip(), top_k=max(1, min(int(top_k), 8)), actor="MCP client")
        db.commit()
        return result


@mcp.tool()
def get_checklist(protocol_id: int) -> dict:
    """Return the site checklist for the active protocol version."""
    from .models import ChecklistItem

    with SessionLocal() as db:
        protocol = _protocol_or_error(db, protocol_id)
        version = get_active_version(db, protocol)
        if version is None:
            return {"protocol_id": protocol_id, "items": []}
        items = (
            db.query(ChecklistItem)
            .filter(ChecklistItem.version_id == version.id)
            .order_by(ChecklistItem.id)
            .all()
        )
        return {"protocol_id": protocol_id, "items": [serialize_checklist_item(item) for item in items]}


@mcp.tool()
def get_evaluation_summary() -> dict:
    """Return the latest evaluation accuracy, tests, latency, and cost summary."""
    report = load_evaluation()
    if not report:
        return {"available": False}
    return {"available": True, "summary": evaluation_summary(report)}


if __name__ == "__main__":
    mcp.run(transport="stdio")
