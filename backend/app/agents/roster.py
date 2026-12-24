"""The six ProtocolPilot agents and their roles."""

from __future__ import annotations

AGENTS = [
    {
        "key": "product_manager",
        "name": "Product Manager Agent",
        "short_name": "PM",
        "mission": "Reads Jira-style tickets and writes user stories, acceptance criteria, and priorities.",
        "focus": "Stories and priorities",
        "color": "lime",
    },
    {
        "key": "architect",
        "name": "Architect Agent",
        "short_name": "AR",
        "mission": "Designs the API, database, agent workflow, and system diagram.",
        "focus": "Design and contracts",
        "color": "teal",
    },
    {
        "key": "backend_developer",
        "name": "Backend Developer Agent",
        "short_name": "BE",
        "mission": "Builds document ingestion, RAG, extraction, and APIs.",
        "focus": "Ingestion, RAG, and APIs",
        "color": "clay",
    },
    {
        "key": "frontend_developer",
        "name": "Frontend Developer Agent",
        "short_name": "FE",
        "mission": "Builds a clean, accessible dashboard.",
        "focus": "Dashboard and review flows",
        "color": "amber",
    },
    {
        "key": "qa_tester",
        "name": "QA Tester Agent",
        "short_name": "QA",
        "mission": "Writes and runs tests, checks extraction accuracy, and blocks bad merges.",
        "focus": "Quality gates and metrics",
        "color": "ink",
    },
    {
        "key": "compliance_auditor",
        "name": "Compliance and Audit Agent",
        "short_name": "CA",
        "mission": "Checks every answer has a citation, logs decisions, and flags low confidence items for human review.",
        "focus": "Citations, audit, and review",
        "color": "moss",
    },
]

AGENT_BY_KEY = {agent["key"]: agent for agent in AGENTS}


def agent_name(key: str) -> str:
    """Return a display name for an agent key."""
    agent = AGENT_BY_KEY.get(key)
    return agent["name"] if agent else key
