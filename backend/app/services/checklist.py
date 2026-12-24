"""Turn extracted protocol rules into a site checklist."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from ..citations import clean_space
from ..models import ChecklistItem, Protocol, ProtocolVersion, Rule


def _short_title(text: str, limit: int = 78) -> str:
    text = clean_space(text)
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rstrip()
    return cut.rsplit(" ", 1)[0] + "…"


def _safety_timing(text: str) -> str:
    lower = text.lower()
    if "within 24 hours" in lower:
        return "Within 24 hours of awareness"
    if "before every dose" in lower:
        return "Before every dose"
    if "after any dose increase" in lower:
        return "After any dose increase"
    if "every scheduled visit" in lower:
        return "Every scheduled visit"
    return "Ongoing during treatment"


def _data_timing(text: str) -> str:
    match = re.search(r"within\s+(\d+)\s+(business days|hours|days)", text, re.I)
    if match:
        return f"Within {match.group(1)} {match.group(2)}"
    if "at least 15 years" in text.lower():
        return "At study close and for 15 years"
    return "After each visit"


def generate_checklist(db: Session, protocol: Protocol, version: ProtocolVersion) -> list[ChecklistItem]:
    """Create and store checklist tasks for one protocol version."""
    rules = (
        db.query(Rule)
        .filter(Rule.version_id == version.id)
        .order_by(Rule.page, Rule.id)
        .all()
    )
    by_type: dict[str, list[Rule]] = {}
    for rule in rules:
        by_type.setdefault(rule.type, []).append(rule)

    items: list[ChecklistItem] = []

    eligibility = by_type.get("inclusion", []) + by_type.get("exclusion", [])
    if eligibility:
        first = eligibility[0]
        inc_count = len(by_type.get("inclusion", []))
        exc_count = len(by_type.get("exclusion", []))
        visits = by_type.get("visit", [])
        before = "Before Day 1"
        if visits:
            before = f"Before Visit {visits[0].structured.get('visit_number', 1)}"
        items.append(
            ChecklistItem(
                protocol_id=protocol.id,
                version_id=version.id,
                title="Confirm eligibility and consent before enrollment",
                description=f"Review {inc_count} inclusion and {exc_count} exclusion criteria. Confirm written informed consent is recorded before any study procedure.",
                category="eligibility",
                owner_role="Study Coordinator",
                timing=before,
                priority="high",
                source_code="ELIG",
                page=first.page,
                quote=first.quote,
            )
        )

    for rule in by_type.get("visit", []):
        data = rule.structured or {}
        assessments = data.get("assessments") or []
        items.append(
            ChecklistItem(
                protocol_id=protocol.id,
                version_id=version.id,
                title=f"Prepare for {data.get('name', rule.code)} ({data.get('timing', '')})",
                description="Complete and record: " + ", ".join(assessments) + ".",
                category="visit",
                owner_role="Site Coordinator",
                timing=data.get("timing") or "Per schedule",
                priority="high" if int(data.get("visit_number", 9)) <= 2 else "medium",
                source_code=rule.code,
                page=rule.page,
                quote=rule.quote,
            )
        )

    for rule in by_type.get("safety", []):
        items.append(
            ChecklistItem(
                protocol_id=protocol.id,
                version_id=version.id,
                title=_short_title(rule.text),
                description=rule.text,
                category="safety",
                owner_role="Safety Lead",
                timing=_safety_timing(rule.text),
                priority="high",
                source_code=rule.code,
                page=rule.page,
                quote=rule.quote,
            )
        )

    for rule in by_type.get("data", []):
        items.append(
            ChecklistItem(
                protocol_id=protocol.id,
                version_id=version.id,
                title=_short_title(rule.text),
                description=rule.text,
                category="data",
                owner_role="Data Manager",
                timing=_data_timing(rule.text),
                priority="medium",
                source_code=rule.code,
                page=rule.page,
                quote=rule.quote,
            )
        )

    for item in items:
        db.add(item)
    db.flush()
    return items
