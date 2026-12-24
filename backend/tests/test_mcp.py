"""Tests for the read-only MCP tool server and brand name consistency."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app import mcp_server

REPO_DIR = Path(__file__).resolve().parents[2]


def test_mcp_tools_return_protocols_rules_answers_and_evaluation(client):
    listed = mcp_server.list_protocols()
    protocols = listed["protocols"]
    assert len(protocols) >= 4
    protocol = next(item for item in protocols if item["protocol_number"] == "HT-301")
    protocol_id = protocol["id"]

    rules = mcp_server.get_protocol_rules(protocol_id, "inclusion")
    assert len(rules["rules"]) == 8
    assert all(rule["quote"] and rule["page"] for rule in rules["rules"])
    with pytest.raises(ValueError, match="Unknown rule type"):
        mcp_server.get_protocol_rules(protocol_id, "unknown")

    checklist = mcp_server.get_checklist(protocol_id)
    assert len(checklist["items"]) >= 10

    asked = mcp_server.ask_protocol(protocol_id, "What is the age limit?")
    assert asked["found"] is True
    assert asked["citations"]

    evaluation = mcp_server.get_evaluation_summary()
    assert evaluation["available"] is True
    assert evaluation["summary"]["eligibility_accuracy"] == 1.0


def test_mcp_tool_surface_is_registered():
    tool_names = {tool.name for tool in mcp_server.mcp._tool_manager.list_tools()}
    assert {
        "list_protocols",
        "get_protocol_rules",
        "ask_protocol",
        "get_checklist",
        "get_evaluation_summary",
    } <= tool_names


def test_brand_name_is_consistent():
    text_suffixes = {".md", ".py", ".ts", ".tsx", ".json", ".yaml", ".yml", ".toml", ".css", ".html"}
    skip_parts = {"node_modules", ".venv", ".next", "out", "storage", "__pycache__", ".git"}
    skip_names = {"package-lock.json", "snapshot.json", "eval_results.json", "latest.json"}
    old_name = re.compile(r"\bClinica\b")
    bad: list[str] = []
    for path in REPO_DIR.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in text_suffixes:
            continue
        if any(part in skip_parts for part in path.parts) or path.name in skip_names:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if old_name.search(text):
            bad.append(str(path.relative_to(REPO_DIR)))
    assert not bad, f"old name found in: {sorted(set(bad))}"
    readme = (REPO_DIR / "README.md").read_text(encoding="utf-8")
    assert readme.startswith("# ProtocolPilot")
    layout = (REPO_DIR / "frontend" / "src" / "app" / "layout.tsx").read_text(encoding="utf-8")
    assert "ProtocolPilot" in layout
