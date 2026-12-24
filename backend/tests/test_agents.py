"""Six-agent LangGraph workflow tests."""

from __future__ import annotations

from app.agents.graph import run_agent_graph
from app.agents.tickets import TICKETS, priority_summary


def _context(**overrides):
    context = {
        "protocol_number": "HT-999",
        "title": "Synthetic test protocol",
        "indication": "Test condition",
        "version_label": "1.0 Original",
        "is_amendment": False,
        "counts": {"total": 26, "inclusion": 6, "exclusion": 4, "visits": 6, "endpoints": 3, "safety": 4, "data": 3, "checklist": 14, "chunks": 18},
        "low_confidence": [],
        "invalid_citations": [],
        "citation_coverage": 1.0,
        "rule_citations": {
            "inclusion": {"page": 3, "quote": "Age 18 years or older.", "section": "3. ELIGIBILITY CRITERIA"},
            "visit": {"page": 4, "quote": "Visit 1 — Screening (Day -14 to -7).", "section": "4. STUDY SCHEDULE AND ASSESSMENTS"},
        },
        "change_stats": None,
    }
    context.update(overrides)
    return context


def test_ticket_source_matches_issue_board():
    assert len(TICKETS) == 10
    assert TICKETS[0]["id"] == "PROTO-101"
    assert TICKETS[-1]["id"] == "PROTO-110"
    grouped = priority_summary()
    assert len(grouped["P0"]) == 7
    assert len(grouped["P1"]) == 3


def test_clean_huddle_has_six_messages_and_full_approval():
    result = run_agent_graph(_context())
    messages = result["messages"]
    assert len(messages) == 6
    assert [m["from_agent"] for m in messages] == [
        "product_manager", "architect", "backend_developer", "frontend_developer", "qa_tester", "compliance_auditor",
    ]
    assert [m["kind"] for m in messages] == ["proposal", "decision", "handoff", "handoff", "review", "approval"]
    assert result["compliance"]["decision"] == "approved"
    assert result["compliance"]["citation_coverage"] == 1.0
    assert all(m["subject"] and m["body"] for m in messages)
    assert all("structured" in m and "citations" in m and "confidence" in m for m in messages)
    assert messages[2]["structured"]["total_rules"] == 26
    assert messages[2]["citations"]


def test_low_confidence_creates_disagreement_fix_and_conditions():
    low = {
        "code": "I8",
        "text": "Investigator believes the participant is likely to adhere.",
        "confidence": 0.6,
        "page": 3,
        "section": "3. ELIGIBILITY CRITERIA",
        "reason": "Needs human judgment.",
        "citation": {"page": 3, "quote": "Investigator believes the participant is likely to adhere.", "section": "3. ELIGIBILITY CRITERIA"},
    }
    result = run_agent_graph(_context(low_confidence=[low]))
    messages = result["messages"]
    assert len(messages) == 9
    kinds = [m["kind"] for m in messages]
    assert kinds.count("disagreement") == 1
    assert kinds.count("fix") == 1
    assert kinds.count("approval") == 2
    assert kinds.count("flag") == 1
    assert result["fix_applied"] is True
    qa = messages[4]
    assert qa["from_agent"] == "qa_tester" and qa["to_agent"] == "backend_developer"
    assert "I disagree with auto-approval" in qa["body"]
    assert "I8" in qa["subject"]
    fix = messages[5]
    assert fix["from_agent"] == "backend_developer" and fix["kind"] == "fix"
    assert fix["structured"]["auto_approve"] is False
    assert fix["structured"]["flagged_codes"] == ["I8"]
    compliance = messages[7]
    assert compliance["kind"] == "approval"
    assert compliance["structured"]["decision"] == "approved_with_conditions"
    assert compliance["structured"]["low_confidence_codes"] == ["I8"]
    flag = messages[8]
    assert flag["kind"] == "flag" and flag["to_agent"] == "all"
    assert result["compliance"]["decision"] == "approved_with_conditions"


def test_invalid_citation_blocks_compliance():
    result = run_agent_graph(_context(invalid_citations=[{"code": "S2", "reason": "quote not found"}]))
    messages = result["messages"]
    assert len(messages) == 8
    assert messages[4]["kind"] == "disagreement"
    assert "lack a valid citation" in messages[4]["subject"]
    assert messages[5]["kind"] == "fix"
    assert result["compliance"]["decision"] == "blocked"
    assert result["compliance"]["citation_coverage"] < 1.0
    assert messages[-1]["kind"] == "flag"


def test_run_agents_api_on_fresh_protocol(client, upload_base):
    protocol = upload_base("HT-301_v1.0.pdf")
    pid = protocol["id"]
    response = client.post(f"/api/protocols/{pid}/agents/run")
    assert response.status_code == 201
    run = response.json()
    assert run["status"] == "completed"
    assert len(run["messages"]) == 9
    assert "QA raised a human review gate" in run["summary"]
    first = run["messages"][0]
    assert first["from_agent"] == "product_manager"
    assert len(first["structured"]["tickets_read"]) == 10
    assert first["structured"]["p0"]
    assert any(message["kind"] == "disagreement" for message in run["messages"])
    assert any(message["kind"] == "fix" for message in run["messages"])

    history = client.get(f"/api/protocols/{pid}/agents").json()["runs"]
    assert len(history) >= 2
    assert history[0]["id"] == run["id"]

    audit = client.get(f"/api/protocols/{pid}/audit?limit=100").json()["events"]
    assert any(event["action"] == "agent_message" and "I8" in event["summary"] for event in audit)

    assert client.post("/api/protocols/999999/agents/run").status_code == 404
