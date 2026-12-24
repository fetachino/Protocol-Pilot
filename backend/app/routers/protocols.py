"""Protocol upload, list, detail, rules, RAG question, and demo reset."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from ..auth import require_role, require_user
from ..config import get_settings
from ..db import get_db
from ..models import Protocol, Rule
from ..schemas import AskRequest
from ..services.pipeline import IngestError, ingest_base_protocol
from ..services.rag import answer_question
from ..services.seed import reset_and_seed
from ..services.serializers import dashboard_data, get_active_version, serialize_protocol_detail, serialize_protocol_summary, serialize_rule

router = APIRouter(prefix="/api", tags=["protocols"])
RULE_TYPES = {"inclusion", "exclusion", "visit", "endpoint", "safety", "data"}


def _get_protocol(db: Session, protocol_id: int) -> Protocol:
    protocol = db.get(Protocol, protocol_id)
    if protocol is None:
        raise HTTPException(status_code=404, detail="Protocol not found.")
    return protocol


@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db)) -> dict:
    return dashboard_data(db)


@router.get("/protocols")
def list_protocols(db: Session = Depends(get_db)) -> dict:
    protocols = db.query(Protocol).order_by(Protocol.created_at.desc(), Protocol.id.desc()).all()
    return {"protocols": [serialize_protocol_summary(db, protocol) for protocol in protocols]}


@router.post("/protocols/upload", status_code=201)
async def upload_protocol(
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
        protocol = ingest_base_protocol(db, file.filename or "protocol.pdf", data)
    except IngestError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return serialize_protocol_detail(db, protocol)


@router.get("/protocols/{protocol_id}")
def get_protocol(protocol_id: int, db: Session = Depends(get_db)) -> dict:
    protocol = _get_protocol(db, protocol_id)
    return serialize_protocol_detail(db, protocol)


@router.get("/protocols/{protocol_id}/rules")
def get_rules(protocol_id: int, type: str | None = Query(default=None), db: Session = Depends(get_db)) -> dict:
    protocol = _get_protocol(db, protocol_id)
    version = get_active_version(db, protocol)
    if version is None:
        return {"rules": []}
    if type is not None and type not in RULE_TYPES:
        raise HTTPException(status_code=400, detail=f"Unknown rule type. Use one of: {', '.join(sorted(RULE_TYPES))}.")
    query = db.query(Rule).filter(Rule.version_id == version.id)
    if type is not None:
        query = query.filter(Rule.type == type)
    rules = query.order_by(Rule.page, Rule.id).all()
    return {"rules": [serialize_rule(rule) for rule in rules]}


@router.post("/protocols/{protocol_id}/ask")
def ask_protocol(
    protocol_id: int,
    body: AskRequest,
    db: Session = Depends(get_db),
    _user: dict = Depends(require_user),
) -> dict:
    protocol = _get_protocol(db, protocol_id)
    version = get_active_version(db, protocol)
    if version is None:
        raise HTTPException(status_code=400, detail="This protocol has no active version.")
    result = answer_question(db, protocol, version, body.question, top_k=body.top_k)
    db.commit()
    return result


@router.post("/demo/reset")
def reset_demo(db: Session = Depends(get_db)) -> dict:
    protocols = reset_and_seed(db)
    return {"status": "ok", "protocols": len(protocols)}
