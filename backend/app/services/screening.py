"""Synthetic patient screening and the human review queue."""

from __future__ import annotations

import time

from sqlalchemy.orm import Session

from ..citations import citation_from_rule
from ..config import get_settings
from ..models import Patient, Protocol, ProtocolVersion, ReviewItem, Rule, Screening, utcnow
from ..observability import record_audit, record_metric


def _compare(actual, op: str, expected) -> bool | None:
    """Compare a patient value with a structured check."""
    if actual is None:
        return None
    try:
        if op == "between":
            low, high = expected
            return float(low) <= float(actual) <= float(high)
        if op in (">=", ">", "<=", "<"):
            left, right = float(actual), float(expected)
            if op == ">=":
                return left >= right
            if op == ">":
                return left > right
            if op == "<=":
                return left <= right
            return left < right
        if op == "==":
            if isinstance(expected, bool):
                return bool(actual) == expected
            if isinstance(expected, (int, float)):
                return float(actual) == float(expected)
            return str(actual).strip().lower() == str(expected).strip().lower()
        if op == "!=":
            return str(actual).strip().lower() != str(expected).strip().lower()
    except (TypeError, ValueError):
        return None
    return None


def _display(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return " and ".join(str(item) for item in value)
    return str(value)


def _rule_check(patient: Patient, rule: Rule) -> dict:
    attrs = patient.attributes or {}
    citation = citation_from_rule(rule)
    check = {
        "rule_id": rule.id,
        "code": rule.code,
        "type": rule.type,
        "text": rule.text,
        "result": "uncertain",
        "rationale": "",
        "confidence": round(rule.confidence, 2),
        "citation": citation,
    }
    structured = rule.structured or None
    if not structured:
        check["rationale"] = "This rule needs human judgment and cannot be machine-checked."
        return check
    field_name = structured.get("field")
    op = structured.get("op", "==")
    expected = structured.get("value")
    actual = attrs.get(field_name)
    condition = _compare(actual, op, expected)
    if condition is None:
        check["rationale"] = f"The patient record has no usable value for {field_name}."
        check["confidence"] = 0.4
        return check
    if rule.type == "inclusion":
        passed = condition
        check["result"] = "pass" if passed else "fail"
        check["rationale"] = f"{field_name} is {_display(actual)}; rule needs {op} {_display(expected)}. This is {'met' if passed else 'not met'}."
    else:
        # For exclusions, the structured check describes the disqualifying condition.
        check["result"] = "fail" if condition else "pass"
        check["rationale"] = f"{field_name} is {_display(actual)}; exclusion condition {op} {_display(expected)} is {'present' if condition else 'absent'}."
    return check


def evaluate_patient(patient: Patient, rules: list[Rule]) -> dict:
    """Evaluate one synthetic patient against eligibility rules."""
    checks = [_rule_check(patient, rule) for rule in rules]
    failed = [c for c in checks if c["result"] == "fail"]
    uncertain = [c for c in checks if c["result"] == "uncertain"]
    if failed:
        status = "ineligible"
        codes = ", ".join(c["code"] for c in failed)
        summary = f"Does not meet {len(failed)} rule(s): {codes}."
    elif uncertain:
        status = "needs_review"
        codes = ", ".join(c["code"] for c in uncertain)
        summary = f"Needs human review: {codes} cannot be confirmed automatically."
    else:
        status = "eligible"
        summary = "Meets every machine-checkable eligibility rule."
    confidences = [c["confidence"] for c in checks] or [0.9]
    confidence = min(confidences)
    if uncertain:
        confidence = min(confidence, 0.6)
    return {"status": status, "confidence": round(confidence, 2), "summary": summary, "checks": checks}


def flag_low_confidence_rules(db: Session, protocol: Protocol, version: ProtocolVersion) -> list[ReviewItem]:
    """Create open review items for rules that need human judgment."""
    created: list[ReviewItem] = []
    rules = (
        db.query(Rule)
        .filter(Rule.version_id == version.id, Rule.needs_review.is_(True))
        .order_by(Rule.page, Rule.id)
        .all()
    )
    for rule in rules:
        exists = (
            db.query(ReviewItem)
            .filter(
                ReviewItem.version_id == version.id,
                ReviewItem.kind == "rule",
                ReviewItem.ref_id == rule.id,
                ReviewItem.status == "open",
            )
            .first()
        )
        if exists:
            continue
        review = ReviewItem(
            protocol_id=protocol.id,
            version_id=version.id,
            kind="rule",
            ref_id=rule.id,
            title=f"{rule.code} needs human review",
            reason=rule.review_reason or "This rule needs human judgment.",
            confidence=rule.confidence,
            status="open",
        )
        db.add(review)
        db.flush()
        record_audit(
            db,
            protocol_id=protocol.id,
            version_id=version.id,
            actor="Compliance and Audit Agent",
            action="review_flagged",
            entity_type="rule",
            entity_id=rule.id,
            summary=f"Flagged {rule.code} for human review: {review.reason}",
            details={"review_id": review.id, "rule_code": rule.code, "confidence": rule.confidence},
            citations=[citation_from_rule(rule)],
            confidence=rule.confidence,
        )
        created.append(review)
    return created


def _screen_one(db: Session, protocol: Protocol, version: ProtocolVersion, patient: Patient, rules: list[Rule]) -> tuple[Screening, ReviewItem | None]:
    # Remove the old screening for this patient and version, plus its open reviews.
    old = (
        db.query(Screening)
        .filter(
            Screening.protocol_id == protocol.id,
            Screening.version_id == version.id,
            Screening.patient_id == patient.id,
        )
        .all()
    )
    if old:
        old_ids = [row.id for row in old]
        db.query(ReviewItem).filter(
            ReviewItem.kind == "screening",
            ReviewItem.ref_id.in_(old_ids),
            ReviewItem.status == "open",
        ).delete(synchronize_session=False)
        db.query(Screening).filter(Screening.id.in_(old_ids)).delete(synchronize_session=False)
        db.flush()

    result = evaluate_patient(patient, rules)
    screening = Screening(
        protocol_id=protocol.id,
        version_id=version.id,
        patient_id=patient.id,
        status=result["status"],
        confidence=result["confidence"],
        summary=result["summary"],
        checks=result["checks"],
    )
    db.add(screening)
    db.flush()

    review: ReviewItem | None = None
    if result["status"] == "needs_review":
        uncertain = [c["code"] for c in result["checks"] if c["result"] == "uncertain"]
        reason = f"Uncertain rule(s): {', '.join(uncertain)}. A named reviewer must confirm before this patient can be eligible."
        review = ReviewItem(
            protocol_id=protocol.id,
            version_id=version.id,
            kind="screening",
            ref_id=screening.id,
            title=f"{patient.subject_code} needs human review",
            reason=reason,
            confidence=screening.confidence,
            status="open",
        )
        db.add(review)
        db.flush()
        citations = [c["citation"] for c in result["checks"] if c["result"] == "uncertain"]
        record_audit(
            db,
            protocol_id=protocol.id,
            version_id=version.id,
            actor="Compliance and Audit Agent",
            action="review_flagged",
            entity_type="screening",
            entity_id=screening.id,
            summary=f"Flagged {patient.subject_code} for human review: {reason}",
            details={"review_id": review.id, "subject_code": patient.subject_code, "uncertain_codes": uncertain},
            citations=citations,
            confidence=screening.confidence,
        )
    return screening, review


def screen_all(
    db: Session,
    protocol: Protocol,
    version: ProtocolVersion,
    patient_ids: list[int] | None = None,
    actor: str = "Study Coordinator",
) -> dict:
    """Screen all synthetic patients (or a subset) against the active version."""
    started = time.perf_counter()
    rules = (
        db.query(Rule)
        .filter(Rule.version_id == version.id, Rule.type.in_(["inclusion", "exclusion"]))
        .order_by(Rule.page, Rule.id)
        .all()
    )
    query = db.query(Patient).order_by(Patient.subject_code)
    if patient_ids is not None:
        query = query.filter(Patient.id.in_(patient_ids))
    patients = query.all()

    results: list[Screening] = []
    counts = {"eligible": 0, "ineligible": 0, "needs_review": 0}
    for patient in patients:
        screening, _ = _screen_one(db, protocol, version, patient, rules)
        results.append(screening)
        counts[screening.status] = counts.get(screening.status, 0) + 1

    latency_ms = (time.perf_counter() - started) * 1000
    record_audit(
        db,
        protocol_id=protocol.id,
        version_id=version.id,
        actor=actor,
        action="screening_run",
        entity_type="protocol_version",
        entity_id=version.id,
        summary=f"Screened {len(results)} synthetic patients: {counts['eligible']} eligible, {counts['ineligible']} ineligible, {counts['needs_review']} need review.",
        details={"counts": counts, "patient_ids": [p.id for p in patients]},
        citations=[],
        confidence=1.0,
    )
    record_metric(db, stage="screening", latency_ms=latency_ms, protocol_id=protocol.id, version_id=version.id, meta={"patients": len(results), "counts": counts})
    open_reviews = (
        db.query(ReviewItem)
        .filter(ReviewItem.protocol_id == protocol.id, ReviewItem.version_id == version.id, ReviewItem.status == "open")
        .order_by(ReviewItem.id)
        .all()
    )
    return {"results": results, "counts": counts, "open_reviews": open_reviews, "latency_ms": round(latency_ms, 2)}


def resolve_review(db: Session, review: ReviewItem, decision: str, reviewer: str, note: str) -> ReviewItem:
    """Record a human decision for a flagged item."""
    review.status = "resolved"
    review.decision = decision
    review.reviewer = reviewer
    review.note = note
    review.resolved_at = utcnow()
    db.flush()

    protocol = db.get(Protocol, review.protocol_id)
    version = db.get(ProtocolVersion, review.version_id)

    if review.kind == "screening":
        screening = db.get(Screening, review.ref_id) if review.ref_id else None
        if screening is not None:
            if decision == "accept":
                screening.status = "eligible"
                screening.confidence = 1.0
                screening.summary = f"Human review by {reviewer}: eligibility accepted."
            else:
                screening.status = "ineligible"
                screening.confidence = 1.0
                screening.summary = f"Human review by {reviewer}: eligibility rejected."
            db.flush()
            record_audit(
                db,
                protocol_id=review.protocol_id,
                version_id=review.version_id,
                actor=reviewer,
                action="review_resolved",
                entity_type="screening",
                entity_id=screening.id,
                summary=f"{reviewer} {decision}ed the screening review for {review.title.replace(' needs human review', '')}.",
                details={"review_id": review.id, "decision": decision, "note": note, "new_status": screening.status},
                citations=[],
                confidence=1.0,
            )
    elif review.kind == "rule":
        rule = db.get(Rule, review.ref_id) if review.ref_id else None
        if rule is not None:
            if decision == "accept":
                rule.needs_review = False
                rule.review_reason = None
                rule.confidence = max(rule.confidence, 0.8)
            else:
                rule.review_reason = f"Reviewer rejected extraction: {note or 'no note'}"
            db.flush()
            record_audit(
                db,
                protocol_id=review.protocol_id,
                version_id=review.version_id,
                actor=reviewer,
                action="review_resolved",
                entity_type="rule",
                entity_id=rule.id,
                summary=f"{reviewer} {decision}ed the extraction review for {rule.code}.",
                details={"review_id": review.id, "decision": decision, "note": note, "rule_code": rule.code},
                citations=[citation_from_rule(rule)],
                confidence=rule.confidence,
            )
            if decision == "accept" and protocol is not None and version is not None and protocol.active_version_id == version.id:
                existing_ids = [
                    row.patient_id
                    for row in db.query(Screening)
                    .filter(Screening.protocol_id == protocol.id, Screening.version_id == version.id)
                    .all()
                ]
                if existing_ids:
                    screen_all(db, protocol, version, patient_ids=existing_ids, actor=f"Auto re-screen after review by {reviewer}")
    return review
