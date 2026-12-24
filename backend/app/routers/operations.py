"""Checklist, synthetic patients, screening, reviews, amendments, and audit."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from ..auth import require_role
from ..config import get_settings
from ..db import get_db
from ..models import (
    Amendment,
    AuditEvent,
    ChecklistItem,
    Patient,
    Protocol,
    ProtocolVersion,
    ReviewItem,
    Screening,
    utcnow,
)
from ..observability import iso, record_audit
from ..schemas import ChecklistUpdateRequest, ResolveReviewRequest, ScreenRequest
from ..services.pipeline import IngestError, ingest_amendment
from ..services.screening import resolve_review, screen_all
from ..services.serializers import (
    get_active_version,
    serialize_amendment,
    serialize_audit_event,
    serialize_checklist_item,
    serialize_patient_summary,
    serialize_protocol_detail,
    serialize_review,
    serialize_screening,
)

router = APIRouter(prefix="/api", tags=["operations"])


def _get_protocol(db: Session, protocol_id: int) -> Protocol:
    protocol = db.get(Protocol, protocol_id)
    if protocol is None:
        raise HTTPException(status_code=404, detail="Protocol not found.")
    return protocol


def _active_version_or_400(db: Session, protocol: Protocol) -> ProtocolVersion:
    version = get_active_version(db, protocol)
    if version is None:
        raise HTTPException(status_code=400, detail="This protocol has no active version.")
    return version


def _patients_payload(db: Session, protocol: Protocol, version: ProtocolVersion) -> list[dict]:
    patients = db.query(Patient).order_by(Patient.subject_code).all()
    screenings = (
        db.query(Screening)
        .filter(Screening.protocol_id == protocol.id, Screening.version_id == version.id)
        .order_by(Screening.id)
        .all()
    )
    latest: dict[int, Screening] = {}
    for row in screenings:
        latest[row.patient_id] = row
    return [serialize_patient_summary(patient, latest.get(patient.id)) for patient in patients]


# ---------------------------------------------------------------------------
# Checklist
# ---------------------------------------------------------------------------

@router.get("/protocols/{protocol_id}/checklist")
def get_checklist(protocol_id: int, db: Session = Depends(get_db)) -> dict:
    protocol = _get_protocol(db, protocol_id)
    version = get_active_version(db, protocol)
    if version is None:
        return {"items": []}
    items = (
        db.query(ChecklistItem)
        .filter(ChecklistItem.version_id == version.id)
        .order_by(ChecklistItem.id)
        .all()
    )
    return {"items": [serialize_checklist_item(item) for item in items]}


@router.patch("/checklist/{item_id}")
def update_checklist_item(
    item_id: int,
    body: ChecklistUpdateRequest,
    db: Session = Depends(get_db),
    user: dict = Depends(require_role("coordinator")),
) -> dict:
    item = db.get(ChecklistItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Checklist item not found.")
    previous = item.status
    item.status = body.status
    item.done_at = utcnow() if body.status == "done" else None
    db.flush()
    record_audit(
        db,
        protocol_id=item.protocol_id,
        version_id=item.version_id,
        actor=user["name"],
        action="checklist_updated",
        entity_type="checklist_item",
        entity_id=item.id,
        summary=f"{user['name']} marked '{item.title}' as {body.status}.",
        details={"from": previous, "to": body.status, "source_code": item.source_code, "actor_role": user["role"]},
        citations=[{"page": item.page, "quote": item.quote}],
        confidence=1.0,
    )
    db.commit()
    db.refresh(item)
    return serialize_checklist_item(item)


# ---------------------------------------------------------------------------
# Patients and screening
# ---------------------------------------------------------------------------

@router.get("/protocols/{protocol_id}/patients")
def get_patients(protocol_id: int, db: Session = Depends(get_db)) -> dict:
    protocol = _get_protocol(db, protocol_id)
    version = _active_version_or_400(db, protocol)
    return {"patients": _patients_payload(db, protocol, version)}


@router.post("/protocols/{protocol_id}/screen")
def run_screening(
    protocol_id: int,
    body: ScreenRequest,
    db: Session = Depends(get_db),
    user: dict = Depends(require_role("coordinator")),
) -> dict:
    protocol = _get_protocol(db, protocol_id)
    version = _active_version_or_400(db, protocol)
    result = screen_all(db, protocol, version, patient_ids=body.patient_ids, actor=user["name"])
    if body.patient_ids is not None and not result["results"]:
        db.rollback()
        raise HTTPException(status_code=404, detail="No synthetic patients match the given patient_ids.")
    db.commit()
    return {
        "results": [serialize_screening(row) for row in result["results"]],
        "counts": result["counts"],
        "open_reviews": [serialize_review(row) for row in result["open_reviews"]],
        "latency_ms": result["latency_ms"],
    }


# ---------------------------------------------------------------------------
# Reviews
# ---------------------------------------------------------------------------

@router.get("/protocols/{protocol_id}/reviews")
def get_reviews(
    protocol_id: int,
    status: Literal["open", "resolved", "all"] = Query(default="open"),
    db: Session = Depends(get_db),
) -> dict:
    protocol = _get_protocol(db, protocol_id)
    query = db.query(ReviewItem).filter(ReviewItem.protocol_id == protocol.id)
    if status == "open":
        version = get_active_version(db, protocol)
        if version is None:
            return {"reviews": []}
        query = query.filter(ReviewItem.version_id == version.id, ReviewItem.status == "open")
    elif status == "resolved":
        query = query.filter(ReviewItem.status == "resolved")
    reviews = query.order_by(ReviewItem.id).all()
    return {"reviews": [serialize_review(review) for review in reviews]}


@router.post("/reviews/{review_id}/resolve")
def resolve_review_item(
    review_id: int,
    body: ResolveReviewRequest,
    db: Session = Depends(get_db),
    user: dict = Depends(require_role("reviewer")),
) -> dict:
    review = db.get(ReviewItem, review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review item not found.")
    if review.status != "open":
        raise HTTPException(status_code=400, detail="This review item is already resolved.")
    resolve_review(db, review, body.decision, user["name"], body.note)
    db.commit()
    db.refresh(review)
    return serialize_review(review)


# ---------------------------------------------------------------------------
# Amendments
# ---------------------------------------------------------------------------

@router.post("/protocols/{protocol_id}/amendments", status_code=201)
async def upload_amendment(
    protocol_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role("coordinator")),
) -> dict:
    settings = get_settings()
    limit = settings.upload_max_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status_code=413, detail=f"The PDF is too large. The limit is {settings.upload_max_mb} MB.")
    try:
        amendment, protocol = ingest_amendment(db, protocol_id, file.filename or "amendment.pdf", data)
    except IngestError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return {
        "amendment": serialize_amendment(db, amendment, include_changes=True),
        "protocol": serialize_protocol_detail(db, protocol),
    }


@router.get("/protocols/{protocol_id}/amendments")
def list_amendments(protocol_id: int, db: Session = Depends(get_db)) -> dict:
    _get_protocol(db, protocol_id)
    amendments = (
        db.query(Amendment)
        .filter(Amendment.protocol_id == protocol_id)
        .order_by(Amendment.id.desc())
        .all()
    )
    return {"amendments": [serialize_amendment(db, item, include_changes=True) for item in amendments]}


@router.get("/amendments/{amendment_id}")
def get_amendment(amendment_id: int, db: Session = Depends(get_db)) -> dict:
    amendment = db.get(Amendment, amendment_id)
    if amendment is None:
        raise HTTPException(status_code=404, detail="Amendment not found.")
    return serialize_amendment(db, amendment, include_changes=True)


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

@router.get("/protocols/{protocol_id}/audit")
def get_audit(
    protocol_id: int,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> dict:
    _get_protocol(db, protocol_id)
    events = (
        db.query(AuditEvent)
        .filter(AuditEvent.protocol_id == protocol_id)
        .order_by(AuditEvent.id.desc())
        .limit(limit)
        .all()
    )
    return {"events": [serialize_audit_event(event) for event in events]}


@router.get("/protocols/{protocol_id}/audit/export")
def export_audit(protocol_id: int, db: Session = Depends(get_db)) -> dict:
    protocol = _get_protocol(db, protocol_id)
    events = (
        db.query(AuditEvent)
        .filter(AuditEvent.protocol_id == protocol.id)
        .order_by(AuditEvent.id.asc())
        .all()
    )
    return {
        "protocol_id": protocol.id,
        "protocol_number": protocol.protocol_number,
        "exported_at": iso(utcnow()),
        "events": [serialize_audit_event(event) for event in events],
    }
