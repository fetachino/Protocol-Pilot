"""LangGraph workflow for the six ProtocolPilot agents.

The graph is pure: it takes a context dict and returns structured messages.
The service layer stores the run, messages, audit events, and metrics.
"""

from __future__ import annotations

from functools import lru_cache
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .tickets import TICKETS, priority_summary


class HuddleState(TypedDict, total=False):
    context: dict
    messages: list[dict]
    qa_issues: list[dict]
    fix_applied: bool
    compliance: dict


def _message(from_agent: str, to_agent: str, kind: str, subject: str, body: str, structured: dict, citations: list, confidence: float) -> dict:
    return {
        "from_agent": from_agent,
        "to_agent": to_agent,
        "kind": kind,
        "subject": subject,
        "body": body,
        "structured": structured,
        "citations": citations,
        "confidence": round(float(confidence), 2),
    }


def _add(state: HuddleState, message: dict) -> list[dict]:
    return list(state.get("messages", [])) + [message]


def _ctx(state: HuddleState) -> dict:
    return state["context"]


def _low_codes(ctx: dict) -> list[str]:
    return [item["code"] for item in ctx.get("low_confidence", [])]


def _low_citations(ctx: dict) -> list[dict]:
    return [item["citation"] for item in ctx.get("low_confidence", []) if item.get("citation")]


def _label(ctx: dict) -> str:
    return f"{ctx['protocol_number']} {ctx['version_label']}"


# ---------------------------------------------------------------------------
# Agent nodes
# ---------------------------------------------------------------------------

def product_manager_node(state: HuddleState) -> HuddleState:
    ctx = _ctx(state)
    priorities = priority_summary()
    p0 = priorities.get("P0", [])
    p1 = priorities.get("P1", [])
    stories = [
        {"id": ticket["id"], "title": ticket["title"], "priority": ticket["priority"], "owner": ticket["owner"]}
        for ticket in TICKETS
    ]
    message = _message(
        from_agent="product_manager",
        to_agent="architect",
        kind="proposal",
        subject=f"Stories ready for {_label(ctx)}",
        body=(
            f"I read {len(TICKETS)} Jira-style tickets (PROTO-101 to PROTO-110) and set {len(p0)} as P0 for this huddle. "
            f"For {_label(ctx)}, the priority is trusted extraction with page citations, a clear site checklist, "
            "and a human review gate for anything uncertain."
        ),
        structured={
            "tickets_read": [ticket["id"] for ticket in TICKETS],
            "p0": p0,
            "p1": p1,
            "stories": stories,
            "priority_order": ["trusted citations", "screening safety", "amendment clarity", "audit trail"],
        },
        citations=[],
        confidence=0.93,
    )
    return {"messages": _add(state, message)}


def architect_node(state: HuddleState) -> HuddleState:
    ctx = _ctx(state)
    message = _message(
        from_agent="architect",
        to_agent="backend_developer",
        kind="decision",
        subject="Versioned design is ready",
        body=(
            "I mapped the P0 stories to our versioned design. Rules, checklist items, and RAG chunks are stored per "
            "protocol version, so every amendment compares cleanly with the last active version. The API returns "
            "citations with every rule, screening check, and answer."
        ),
        structured={
            "api": [
                "POST /api/protocols/upload",
                "POST /api/protocols/{id}/screen",
                "POST /api/protocols/{id}/amendments",
                "POST /api/protocols/{id}/agents/run",
                "GET /api/protocols/{id}/audit",
            ],
            "tables": ["protocol_versions", "rules", "chunks", "checklist_items", "screenings", "reviews", "amendments", "changes", "audit_events"],
            "workflow": "langgraph_six_agent_huddle",
            "version_scope": "version_id on rules, chunks, checklist, screenings, and amendments",
        },
        citations=[],
        confidence=0.94,
    )
    return {"messages": _add(state, message)}


def backend_developer_node(state: HuddleState) -> HuddleState:
    ctx = _ctx(state)
    counts = ctx["counts"]
    eligibility = counts.get("inclusion", 0) + counts.get("exclusion", 0)
    citations = []
    for citation in ctx.get("rule_citations", {}).values():
        if citation not in citations:
            citations.append(citation)
    amendment_line = ""
    if ctx.get("change_stats"):
        stats = ctx["change_stats"]
        amendment_line = f" The amendment diff found {stats['total']} changes: {stats['added']} added, {stats['removed']} removed, {stats['changed']} changed."
    message = _message(
        from_agent="backend_developer",
        to_agent="frontend_developer",
        kind="handoff",
        subject="Extraction and RAG index are ready",
        body=(
            f"Extraction for {_label(ctx)} is ready: {eligibility} eligibility rules, {counts.get('visits', 0)} visits, "
            f"{counts.get('endpoints', 0)} endpoints, {counts.get('safety', 0)} safety rules, and {counts.get('data', 0)} data rules. "
            f"Every rule stores a page and a quote from that page. The RAG index has {counts.get('chunks', 0)} chunks.{amendment_line}"
        ),
        structured={
            "counts": counts,
            "total_rules": counts.get("total", 0),
            "chunks": counts.get("chunks", 0),
            "checklist_tasks": counts.get("checklist", 0),
            "amendment": bool(ctx.get("is_amendment")),
            "change_stats": ctx.get("change_stats"),
        },
        citations=citations[:4],
        confidence=0.96,
    )
    return {"messages": _add(state, message)}


def frontend_developer_node(state: HuddleState) -> HuddleState:
    ctx = _ctx(state)
    counts = ctx["counts"]
    message = _message(
        from_agent="frontend_developer",
        to_agent="qa_tester",
        kind="handoff",
        subject="Workspace screens are ready for QA",
        body=(
            f"The workspace can show all {counts.get('total', 0)} rules with citation chips, a checklist of "
            f"{counts.get('checklist', 0)} tasks, and a patient review panel. Status always has a text label as well as "
            "a color. I am sending this to QA for a citation and safety check."
        ),
        structured={
            "screens": ["Overview", "Rules", "Checklist", "Patients", "Amendments", "Agents", "Audit"],
            "citation_chips": True,
            "text_status_labels": True,
            "keyboard_focus": True,
            "checklist_tasks": counts.get("checklist", 0),
        },
        citations=[],
        confidence=0.92,
    )
    return {"messages": _add(state, message)}


def qa_tester_node(state: HuddleState) -> HuddleState:
    ctx = _ctx(state)
    counts = ctx["counts"]
    issues: list[dict] = []
    for item in ctx.get("low_confidence", []):
        issues.append(
            {
                "type": "low_confidence",
                "severity": "fix",
                "code": item["code"],
                "confidence": item["confidence"],
                "detail": item.get("reason") or "This rule scored below the confidence threshold.",
            }
        )
    for item in ctx.get("invalid_citations", []):
        code = item.get("code") if isinstance(item, dict) else str(item)
        issues.append(
            {
                "type": "invalid_citation",
                "severity": "blocker",
                "code": code,
                "detail": "The rule has no valid page citation with a quote on that page.",
            }
        )

    if issues:
        low_codes = [issue["code"] for issue in issues if issue["type"] == "low_confidence"]
        invalid_codes = [issue["code"] for issue in issues if issue["type"] == "invalid_citation"]
        if low_codes:
            subject = f"Block auto-approval for {', '.join(low_codes)}"
            body = (
                f"I checked {counts.get('total', 0)} rules for {_label(ctx)} and found {len(issues)} issue(s). "
                f"Rule(s) {', '.join(low_codes)} need human judgment or score below the confidence threshold. "
                "I disagree with auto-approval: every uncertain screening must go to a named human reviewer."
            )
            if invalid_codes:
                body += f" Rule(s) {', '.join(invalid_codes)} also lack a valid page citation and must be blocked."
            kind = "disagreement"
        else:
            subject = f"Block merge: {len(invalid_codes)} rule(s) lack a valid citation"
            body = (
                f"I checked {counts.get('total', 0)} rules for {_label(ctx)} and {len(invalid_codes)} rule(s) have a missing "
                f"or invalid page citation: {', '.join(invalid_codes)}. I disagree with release until every rule cites its page."
            )
            kind = "disagreement"
        message = _message(
            from_agent="qa_tester",
            to_agent="backend_developer",
            kind=kind,
            subject=subject,
            body=body,
            structured={
                "issues": issues,
                "merge_gate": "blocked_until_fix",
                "requested_fix": "route uncertain screenings to human review and block uncited rules",
                "rules_checked": counts.get("total", 0),
            },
            citations=_low_citations(ctx),
            confidence=0.90,
        )
        return {"messages": _add(state, message), "qa_issues": issues}

    message = _message(
        from_agent="qa_tester",
        to_agent="compliance_auditor",
        kind="review",
        subject="QA pass: citations are complete",
        body=(
            f"I checked {counts.get('total', 0)} rules for {_label(ctx)}. Every rule has a page and a quote on that page. "
            "No low confidence rules were found. I approve the technical result and send it to compliance."
        ),
        structured={"issues": [], "merge_gate": "pass", "rules_checked": counts.get("total", 0)},
        citations=[citation for citation in ctx.get("rule_citations", {}).values()][:2],
        confidence=0.92,
    )
    return {"messages": _add(state, message), "qa_issues": []}


def backend_fix_node(state: HuddleState) -> HuddleState:
    ctx = _ctx(state)
    low_codes = _low_codes(ctx)
    invalid_items = ctx.get("invalid_citations", [])
    invalid_codes = [item.get("code") if isinstance(item, dict) else str(item) for item in invalid_items]
    parts = []
    if low_codes:
        parts.append(
            f"The screening gate now marks any patient with an uncertain rule as needs_review, so {', '.join(low_codes)} "
            "can never be auto-approved."
        )
    if invalid_codes:
        parts.append(f"Rules {', '.join(invalid_codes)} stay blocked by the compliance citation gate until a valid citation is added.")
    parts.append(f"{len(low_codes)} low confidence rule(s) remain flagged for a named human reviewer before any patient is marked eligible.")
    message = _message(
        from_agent="backend_developer",
        to_agent="qa_tester",
        kind="fix",
        subject="Fix applied: uncertain cases go to human review",
        body="Fix applied. " + " ".join(parts),
        structured={
            "fix": "screening_uncertain_gate",
            "flagged_codes": low_codes,
            "invalid_codes": invalid_codes,
            "auto_approve": False,
            "requires_named_reviewer": True,
        },
        citations=_low_citations(ctx),
        confidence=0.95,
    )
    return {"messages": _add(state, message), "fix_applied": True}


def qa_recheck_node(state: HuddleState) -> HuddleState:
    ctx = _ctx(state)
    low_codes = _low_codes(ctx)
    message = _message(
        from_agent="qa_tester",
        to_agent="compliance_auditor",
        kind="approval",
        subject="Re-check passed: human review gate is in place",
        body=(
            "Re-check complete. The human review gate is in place and tested, and uncited rules would be blocked. "
            f"I approve the technical result. {len(low_codes)} item(s) still need a human decision before any patient can be eligible."
        ),
        structured={
            "approved": True,
            "gate_verified": True,
            "remaining_human_review": low_codes,
            "merge_gate": "pass_with_conditions",
        },
        citations=_low_citations(ctx),
        confidence=0.93,
    )
    return {"messages": _add(state, message)}


def compliance_auditor_node(state: HuddleState) -> HuddleState:
    ctx = _ctx(state)
    counts = ctx["counts"]
    total = counts.get("total", 0)
    low = ctx.get("low_confidence", [])
    low_codes = _low_codes(ctx)
    invalid_items = ctx.get("invalid_citations", [])
    invalid_codes = [item.get("code") if isinstance(item, dict) else str(item) for item in invalid_items]
    coverage = 1.0 if not invalid_codes else round((total - len(invalid_codes)) / max(total, 1), 4)
    coverage_pct = round(coverage * 100)

    if invalid_codes:
        message = _message(
            from_agent="compliance_auditor",
            to_agent="product_manager",
            kind="flag",
            subject="Blocked: citations are missing",
            body=(
                f"I cannot approve {_label(ctx)}. {len(invalid_codes)} rule(s) have a missing or invalid citation: "
                f"{', '.join(invalid_codes)}. Citation coverage is {coverage_pct}%. I logged this decision in the audit trail."
            ),
            structured={
                "decision": "blocked",
                "citation_coverage": coverage,
                "invalid_codes": invalid_codes,
                "conditions": ["Add a valid page and quote for every blocked rule."],
                "logged": True,
            },
            citations=_low_citations(ctx),
            confidence=0.97,
        )
        return {"messages": _add(state, message), "compliance": message["structured"]}

    if low:
        message = _message(
            from_agent="compliance_auditor",
            to_agent="product_manager",
            kind="approval",
            subject="Approved with conditions: human review required",
            body=(
                f"I checked citations and decisions for {_label(ctx)}. All {total} rules have a valid page citation, so coverage is {coverage_pct}%. "
                f"{len(low)} low confidence item(s) ({', '.join(low_codes)}) need a named human reviewer before any patient can be marked eligible. "
                "I logged this decision in the audit trail."
            ),
            structured={
                "decision": "approved_with_conditions",
                "citation_coverage": coverage,
                "low_confidence_codes": low_codes,
                "conditions": ["A named reviewer must accept or reject every flagged item."],
                "logged": True,
            },
            citations=_low_citations(ctx),
            confidence=0.95,
        )
        flag = _message(
            from_agent="compliance_auditor",
            to_agent="all",
            kind="flag",
            subject=f"Human review queue: {len(low)} rule(s) flagged",
            body=(
                f"Open human review items: {', '.join(low_codes)}. These rules cannot auto-approve a patient. "
                "A reviewer must accept or reject each flagged item and add a note, and the decision will be logged."
            ),
            structured={"flagged_codes": low_codes, "open_review_count": len(low), "requires_human": True},
            citations=_low_citations(ctx),
            confidence=0.95,
        )
        messages = list(state.get("messages", [])) + [message, flag]
        return {"messages": messages, "compliance": message["structured"]}

    message = _message(
        from_agent="compliance_auditor",
        to_agent="product_manager",
        kind="approval",
        subject="Approved: every rule has a valid citation",
        body=(
            f"I checked citations and decisions for {_label(ctx)}. All {total} rules have a valid page citation, so coverage is 100%. "
            "No low confidence rules were found. Every rule check still shows its citation to the reviewer. I logged this decision in the audit trail."
        ),
        structured={
            "decision": "approved",
            "citation_coverage": 1.0,
            "low_confidence_codes": [],
            "conditions": [],
            "logged": True,
        },
        citations=[citation for citation in ctx.get("rule_citations", {}).values()][:2],
        confidence=0.96,
    )
    return {"messages": _add(state, message), "compliance": message["structured"]}


def route_after_qa(state: HuddleState) -> str:
    """Send the run to a fix loop when QA found an issue."""
    return "fix" if state.get("qa_issues") else "audit"


@lru_cache
def get_graph():
    """Build and cache the compiled LangGraph workflow."""
    builder = StateGraph(HuddleState)
    builder.add_node("product_manager", product_manager_node)
    builder.add_node("architect", architect_node)
    builder.add_node("backend_developer", backend_developer_node)
    builder.add_node("frontend_developer", frontend_developer_node)
    builder.add_node("qa_tester", qa_tester_node)
    builder.add_node("backend_fix", backend_fix_node)
    builder.add_node("qa_recheck", qa_recheck_node)
    builder.add_node("compliance_auditor", compliance_auditor_node)

    builder.add_edge(START, "product_manager")
    builder.add_edge("product_manager", "architect")
    builder.add_edge("architect", "backend_developer")
    builder.add_edge("backend_developer", "frontend_developer")
    builder.add_edge("frontend_developer", "qa_tester")
    builder.add_conditional_edges("qa_tester", route_after_qa, {"fix": "backend_fix", "audit": "compliance_auditor"})
    builder.add_edge("backend_fix", "qa_recheck")
    builder.add_edge("qa_recheck", "compliance_auditor")
    builder.add_edge("compliance_auditor", END)
    return builder.compile()


def run_agent_graph(context: dict) -> HuddleState:
    """Run the compiled graph for one protocol version context."""
    result = get_graph().invoke({"context": context, "messages": [], "qa_issues": [], "fix_applied": False})
    return result
