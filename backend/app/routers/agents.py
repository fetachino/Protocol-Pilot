"""Agent roster, run history, and manual huddle runs."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..agents.roster import AGENTS
from ..agents.service import run_agent_huddle
from ..auth import require_role
from ..db import get_db
from ..models import AgentRun, Protocol
from ..services.serializers import get_active_version, serialize_run_with_messages

router = APIRouter(prefix="/api", tags=["agents"])


@router.get("/agents")
def get_agents(db: Session = Depends(get_db)) -> dict:
    latest = db.query(AgentRun).order_by(AgentRun.id.desc()).first()
    return {
        "agents": AGENTS,
        "latest_run": serialize_run_with_messages(db, latest) if latest else None,
    }


@router.get("/protocols/{protocol_id}/agents")
def get_protocol_agents(protocol_id: int, db: Session = Depends(get_db)) -> dict:
    protocol = db.get(Protocol, protocol_id)
    if protocol is None:
        raise HTTPException(status_code=404, detail="Protocol not found.")
    runs = (
        db.query(AgentRun)
        .filter(AgentRun.protocol_id == protocol.id)
        .order_by(AgentRun.id.desc())
        .all()
    )
    return {"runs": [serialize_run_with_messages(db, run) for run in runs]}


@router.post("/protocols/{protocol_id}/agents/run", status_code=201)
def run_agents(
    protocol_id: int,
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role("coordinator")),
) -> dict:
    protocol = db.get(Protocol, protocol_id)
    if protocol is None:
        raise HTTPException(status_code=404, detail="Protocol not found.")
    version = get_active_version(db, protocol)
    if version is None:
        raise HTTPException(status_code=400, detail="This protocol has no active version.")
    run = run_agent_huddle(db, protocol, version, run_type="protocol_huddle")
    db.commit()
    db.refresh(run)
    return serialize_run_with_messages(db, run)
