"""Analytics export tests."""

from __future__ import annotations

import csv
import json

from app.db import SessionLocal
from app.services.analytics import TABLES, export_analytics


def test_export_analytics_writes_csv_files_and_manifest(client, tmp_path):
    with SessionLocal() as db:
        result = export_analytics(db, tmp_path)

    assert result["output_dir"] == str(tmp_path)
    for filename in TABLES:
        path = tmp_path / filename
        assert path.exists(), filename
        assert result["tables"][filename] >= 0

    # Other tests share the session database and may add uploaded protocols.
    assert result["tables"]["protocols.csv"] >= 4
    assert result["tables"]["rules.csv"] >= 100
    assert result["tables"]["audit_events.csv"] > 0
    assert result["tables"]["evaluation_metrics.csv"] >= 5

    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source"].startswith("ProtocolPilot")
    assert manifest["tables"] == result["tables"]

    with (tmp_path / "protocols.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == result["tables"]["protocols.csv"]
    assert {"HT-301", "HT-402", "HT-501", "HT-601"}.issubset({row["protocol_number"] for row in rows})

    with (tmp_path / "rules.csv").open(encoding="utf-8", newline="") as handle:
        rule_rows = list(csv.DictReader(handle))
    first = rule_rows[0]
    assert first["quote"], "every rule row must keep its citation quote"
    structured = json.loads(first["structured"]) if first["structured"] else {}
    assert isinstance(structured, dict)

    with (tmp_path / "evaluation_metrics.csv").open(encoding="utf-8", newline="") as handle:
        metrics = {row["metric"]: row["value"] for row in csv.DictReader(handle)}
    assert "eligibility_accuracy" in metrics
    assert "citation_accuracy" in metrics
    assert "test_pass_rate" in metrics
