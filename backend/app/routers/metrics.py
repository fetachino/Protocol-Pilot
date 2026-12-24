"""Metrics and evaluation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..services.serializers import load_evaluation, metrics_data

router = APIRouter(prefix="/api", tags=["metrics"])


@router.get("/metrics")
def get_metrics(db: Session = Depends(get_db)) -> dict:
    return metrics_data(db)


@router.get("/evaluation")
def get_evaluation() -> dict:
    report = load_evaluation()
    if report is None:
        return {"available": False}
    return report
