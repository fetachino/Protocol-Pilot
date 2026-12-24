"""Evaluation harness tests on an isolated database."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.models import Base
from app.services.evaluation import render_markdown, run_dataset_evaluation

BACKEND_DIR = Path(__file__).resolve().parent.parent


def test_evaluation_pipeline_meets_accuracy_targets():
    db_file = BACKEND_DIR / "storage" / "eval_test.db"
    if db_file.exists():
        db_file.unlink()
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    try:
        with Session() as db:
            report = run_dataset_evaluation(db, get_settings().data_path)
    finally:
        engine.dispose()
        if db_file.exists():
            db_file.unlink()

    assert report["dataset"]["documents"] == 8
    assert report["dataset"]["base_protocols"] == 4
    assert report["dataset"]["amendments"] == 4
    assert report["dataset"]["patients"] == 12
    assert report["eligibility"]["accuracy"] == 1.0
    assert report["eligibility"]["f1"] == 1.0
    assert report["eligibility"]["false_positive"] == 0
    assert report["eligibility"]["false_negative"] == 0
    assert report["citation"]["accuracy"] == 1.0
    assert report["citation"]["rules_checked"] == 224
    assert report["visits"]["accuracy"] == 1.0
    assert report["visits"]["f1"] == 1.0
    assert report["amendments"]["f1"] == 1.0
    assert report["amendments"]["exact_match_accuracy"] == 1.0
    assert report["amendments"]["amendments_checked"] == 4
    assert report["amendments"]["true_positive"] == 30
    assert report["latency_ms"]["median"] > 0
    assert report["latency_ms"]["p95"] >= report["latency_ms"]["median"]
    assert report["cost"]["per_document_usd"] == 0.0
    assert len(report["per_document"]) == 8
    assert len(report["amendments_detail"]) == 4
    assert all(row["exact_match"] for row in report["amendments_detail"])
    assert len(report["changes"]) == 30
    assert any(change["change_type"] == "added" for change in report["changes"])
    assert any(change["change_type"] == "changed" for change in report["changes"])

    markdown = render_markdown(report)
    assert markdown.startswith("# ProtocolPilot Evaluation Report")
    assert "Eligibility extraction accuracy" in markdown
    assert "Citation accuracy" in markdown
    assert "Amendment change detection" in markdown
    assert "Cost per document" in markdown
    assert "HT-301_v2.0_amendment.pdf" in markdown
