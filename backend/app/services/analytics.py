"""Export demo tables to simple CSV files for a data platform.

These files are small and flat, so they can be loaded into Databricks with
Unity Catalog or opened in a spreadsheet. All data is synthetic.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import AuditEvent, Protocol, ReviewItem, Rule, Screening

TABLES: dict[str, list[str]] = {
    "protocols.csv": ["id", "protocol_number", "title", "indication", "active_version_id", "created_at"],
    "rules.csv": [
        "id", "protocol_id", "version_id", "code", "type", "subtype", "text",
        "normalized_text", "structured", "page", "quote", "section", "confidence",
        "needs_review", "review_reason",
    ],
    "screenings.csv": [
        "id", "protocol_id", "version_id", "patient_id", "status", "confidence", "summary", "checks",
    ],
    "reviews.csv": [
        "id", "protocol_id", "version_id", "kind", "ref_id", "title", "reason", "confidence",
        "status", "decision", "reviewer", "note", "created_at", "resolved_at",
    ],
    "audit_events.csv": [
        "id", "protocol_id", "version_id", "actor", "action", "entity_type", "entity_id",
        "summary", "details", "citations", "confidence", "created_at",
    ],
    "evaluation_metrics.csv": ["metric", "value"],
}


def _time(value: datetime | None) -> str:
    """Return an ISO time string, or an empty string when missing."""
    if value is None:
        return ""
    return value.isoformat()


def _json(value: object) -> str:
    """Return compact JSON so a CSV cell stays easy to parse later."""
    return json.dumps(value or {}, ensure_ascii=False, separators=(",", ":"))


def _write_csv(path: Path, columns: list[str], rows: list[dict]) -> int:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return len(rows)


def _evaluation_rows() -> list[dict]:
    """Read the latest evaluation report and return key metrics as rows."""
    settings = get_settings()
    candidates = [Path(settings.eval_report_path), settings.data_path / "eval" / "latest.json"]
    report_path = next((path for path in candidates if path.exists()), None)
    if report_path is None:
        return []
    report = json.loads(report_path.read_text(encoding="utf-8"))
    metrics: dict[str, object] = {
        "generated_at": report.get("generated_at", ""),
        "eligibility_accuracy": (report.get("eligibility") or {}).get("accuracy"),
        "citation_accuracy": (report.get("citation") or {}).get("accuracy"),
        "visit_accuracy": (report.get("visits") or {}).get("accuracy"),
        "amendment_change_f1": (report.get("amendments") or {}).get("f1"),
        "amendment_exact_match": (report.get("amendments") or {}).get("exact_match_accuracy"),
        "median_latency_ms": (report.get("latency_ms") or {}).get("median"),
        "cost_per_document_usd": (report.get("cost") or {}).get("per_document_usd"),
        "test_pass_rate": (report.get("tests") or {}).get("pass_rate"),
        "test_coverage": (report.get("tests") or {}).get("coverage"),
    }
    return [{"metric": key, "value": value} for key, value in metrics.items()]


def export_analytics(db: Session, out_dir: Path) -> dict:
    """Write six CSV files and a small manifest. Returns counts per file."""
    out_dir.mkdir(parents=True, exist_ok=True)

    protocols = [
        {
            "id": item.id,
            "protocol_number": item.protocol_number,
            "title": item.title,
            "indication": item.indication,
            "active_version_id": item.active_version_id,
            "created_at": _time(item.created_at),
        }
        for item in db.query(Protocol).order_by(Protocol.id).all()
    ]
    rules = [
        {
            "id": item.id,
            "protocol_id": item.protocol_id,
            "version_id": item.version_id,
            "code": item.code,
            "type": item.type,
            "subtype": item.subtype or "",
            "text": item.text,
            "normalized_text": item.normalized_text,
            "structured": _json(item.structured),
            "page": item.page,
            "quote": item.quote,
            "section": item.section,
            "confidence": item.confidence,
            "needs_review": item.needs_review,
            "review_reason": item.review_reason or "",
        }
        for item in db.query(Rule).order_by(Rule.id).all()
    ]
    screenings = [
        {
            "id": item.id,
            "protocol_id": item.protocol_id,
            "version_id": item.version_id,
            "patient_id": item.patient_id,
            "status": item.status,
            "confidence": item.confidence,
            "summary": item.summary,
            "checks": _json(item.checks),
        }
        for item in db.query(Screening).order_by(Screening.id).all()
    ]
    reviews = [
        {
            "id": item.id,
            "protocol_id": item.protocol_id,
            "version_id": item.version_id,
            "kind": item.kind,
            "ref_id": item.ref_id,
            "title": item.title,
            "reason": item.reason,
            "confidence": item.confidence,
            "status": item.status,
            "decision": item.decision or "",
            "reviewer": item.reviewer or "",
            "note": item.note or "",
            "created_at": _time(item.created_at),
            "resolved_at": _time(item.resolved_at),
        }
        for item in db.query(ReviewItem).order_by(ReviewItem.id).all()
    ]
    audit_events = [
        {
            "id": item.id,
            "protocol_id": item.protocol_id,
            "version_id": item.version_id,
            "actor": item.actor,
            "action": item.action,
            "entity_type": item.entity_type,
            "entity_id": item.entity_id,
            "summary": item.summary,
            "details": _json(item.details),
            "citations": _json(item.citations),
            "confidence": item.confidence,
            "created_at": _time(item.created_at),
        }
        for item in db.query(AuditEvent).order_by(AuditEvent.id).all()
    ]

    rows_by_file = {
        "protocols.csv": protocols,
        "rules.csv": rules,
        "screenings.csv": screenings,
        "reviews.csv": reviews,
        "audit_events.csv": audit_events,
        "evaluation_metrics.csv": _evaluation_rows(),
    }
    counts: dict[str, int] = {}
    for filename, columns in TABLES.items():
        counts[filename] = _write_csv(out_dir / filename, columns, rows_by_file[filename])

    manifest = {
        "generated_at": _time(datetime.now(timezone.utc)),
        "source": "ProtocolPilot synthetic demo data",
        "tables": counts,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"output_dir": str(out_dir), "tables": counts, "generated_at": manifest["generated_at"]}
