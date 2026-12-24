"""Jira-style tickets that the Product Manager Agent reads.

These mirror the public GitHub Issues #1 to #10 in the repo.
"""

from __future__ import annotations

TICKETS = [
    {
        "id": "PROTO-101",
        "issue": 1,
        "title": "Upload protocol PDF and extract cited rules",
        "priority": "P0",
        "owner": "backend_developer",
        "story": "As a clinical operations lead, I want to upload a synthetic protocol PDF and get structured rules with page citations.",
        "acceptance": [
            "PDF upload is checked for type and size.",
            "Eligibility, visits, endpoints, safety, and data rules are extracted.",
            "Every extracted rule has a page number and a short quote from that page.",
        ],
    },
    {
        "id": "PROTO-102",
        "issue": 2,
        "title": "Build rule data model and RAG index",
        "priority": "P0",
        "owner": "architect",
        "story": "As the system, we need one clear data model for rules, citations, chunks, checklist items, screenings, reviews, changes, and audit events.",
        "acceptance": [
            "PostgreSQL schema works with pgvector for embeddings.",
            "SQLite works for local tests.",
            "Each protocol version keeps its own rules so amendments can be compared.",
        ],
    },
    {
        "id": "PROTO-103",
        "issue": 3,
        "title": "Generate a site checklist from extracted rules",
        "priority": "P0",
        "owner": "backend_developer",
        "story": "As a site coordinator, I want a checklist of tasks with owners, timing, and citations.",
        "acceptance": [
            "Tasks come from visits, safety rules, data rules, and eligibility steps.",
            "Every task shows an owner role, due timing, priority, and source page.",
        ],
    },
    {
        "id": "PROTO-104",
        "issue": 4,
        "title": "Screen synthetic patients and flag uncertain cases",
        "priority": "P0",
        "owner": "compliance_auditor",
        "story": "As a reviewer, I want synthetic patients screened against eligibility rules and uncertain cases sent to a human review queue.",
        "acceptance": [
            "Clear pass or fail shows for each rule with a citation.",
            "Low confidence or non-machine-checkable rules are never auto-approved.",
            "A reviewer can accept or reject a flagged item and the decision is logged.",
        ],
    },
    {
        "id": "PROTO-105",
        "issue": 5,
        "title": "Upload an amendment and detect changed rules",
        "priority": "P0",
        "owner": "backend_developer",
        "story": "As a protocol manager, I want to upload an amended PDF and see what changed.",
        "acceptance": [
            "Added, removed, and changed rules are listed by type.",
            "Old and new text, pages, and changed fields are shown.",
            "Unchanged rules are not listed as changes.",
        ],
    },
    {
        "id": "PROTO-106",
        "issue": 6,
        "title": "Show six agents talking with structured messages",
        "priority": "P1",
        "owner": "product_manager",
        "story": "As a user, I want to see how the six agents work together, where they disagree, and how fixes are made.",
        "acceptance": [
            "Messages show sender, receiver, kind, subject, body, and citations.",
            "Decisions, disagreements, and fixes are easy to find.",
            "The same messages are exported to docs/AGENT_LOG.md.",
        ],
    },
    {
        "id": "PROTO-107",
        "issue": 7,
        "title": "Add audit trail and observability metrics",
        "priority": "P0",
        "owner": "compliance_auditor",
        "story": "As a compliance reviewer, I want every decision logged and key metrics visible.",
        "acceptance": [
            "Audit events record uploads, extractions, screenings, reviews, amendments, and answers.",
            "Metrics show latency, token cost, citation coverage, accuracy, and test coverage.",
            "Structured logs and a Prometheus endpoint are available.",
        ],
    },
    {
        "id": "PROTO-108",
        "issue": 8,
        "title": "Build a distinct, accessible dashboard and brand",
        "priority": "P1",
        "owner": "frontend_developer",
        "story": "As a user, I want a clean dashboard that does not look like a generic AI template.",
        "acceptance": [
            "Custom warm paper and ink palette, editorial type, and clear hierarchy.",
            "Logo, favicon, and responsive layouts on all main screens.",
            "Keyboard access and readable contrast for all controls.",
        ],
    },
    {
        "id": "PROTO-109",
        "issue": 9,
        "title": "Create labeled evaluation data and report accuracy",
        "priority": "P0",
        "owner": "qa_tester",
        "story": "As QA, I want a labeled synthetic dataset and a repeatable evaluation script.",
        "acceptance": [
            "Report eligibility accuracy, citation accuracy, visit accuracy, and amendment change accuracy.",
            "Report test pass rate, latency, and cost per document.",
            "Results are written to docs/EVALUATION.md from a real run.",
        ],
    },
    {
        "id": "PROTO-110",
        "issue": 10,
        "title": "Deploy publicly and publish the narrated demo",
        "priority": "P1",
        "owner": "architect",
        "story": "As a reviewer, I want public links, screenshots, and a short narrated demo.",
        "acceptance": [
            "Frontend and backend links are public and tested.",
            "Demo video is under 2 minutes, narrated, and shows click pulses.",
            "README has the video link at the top, screenshots, diagram, stack, results, and limits.",
        ],
    },
]


def priority_summary() -> dict:
    """Group ticket IDs by priority for the PM agent message."""
    grouped: dict[str, list[str]] = {}
    for ticket in TICKETS:
        grouped.setdefault(ticket["priority"], []).append(ticket["id"])
    return grouped
