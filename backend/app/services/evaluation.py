"""Evaluate extraction, citations, visits, and amendment changes on the labeled set."""

from __future__ import annotations

import json
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from pypdf import PdfReader
from sqlalchemy.orm import Session

from ..citations import normalize_for_match, quote_in_page
from ..models import Change, Rule
from .pipeline import ingest_amendment, ingest_base_protocol
from .serializers import get_active_version


def _canonical_structured(value: dict | None):
    if not value:
        return None
    field = value.get("field")
    if not field:
        return None
    return (field, value.get("op"), _canonical_value(value.get("value")))


def _canonical_value(value):
    if isinstance(value, list):
        return tuple(_canonical_value(item) for item in value)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return value


def _signature(rule: dict) -> tuple:
    return (rule["type"], normalize_for_match(rule["text"]), _canonical_structured(rule.get("structured")))


def _change_key(change: dict) -> tuple:
    return (
        change["rule_type"],
        change["change_type"],
        normalize_for_match(change.get("old_text", "")),
        normalize_for_match(change.get("new_text", "")),
    )


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((pct / 100) * (len(ordered) - 1)))))
    return round(ordered[index], 2)


def _prf(tp: int, fp: int, fn: int) -> dict:
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    accuracy = tp / (tp + fp + fn) if (tp + fp + fn) else 1.0
    return {
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "accuracy": round(accuracy, 4),
    }


def _score_eligibility(gold_rules: list[dict], extracted_rules: list[Rule]) -> tuple[int, int, int]:
    gold = Counter(_signature(rule) for rule in gold_rules if rule["type"] in ("inclusion", "exclusion"))
    found = Counter(_signature({"type": rule.type, "text": rule.text, "structured": rule.structured}) for rule in extracted_rules if rule.type in ("inclusion", "exclusion"))
    tp = sum(min(gold[key], found[key]) for key in gold.keys() | found.keys())
    fp = sum(found.values()) - tp
    fn = sum(gold.values()) - tp
    return tp, fp, fn


def _score_citations(label_rules: list[dict], extracted_rules: list[Rule], pages: list[str]) -> tuple[int, int]:
    gold_pages = {(rule["type"], normalize_for_match(rule["text"])): rule["page"] for rule in label_rules}
    correct = 0
    for rule in extracted_rules:
        key = (rule.type, normalize_for_match(rule.text))
        gold_page = gold_pages.get(key)
        page_ok = 1 <= rule.page <= len(pages)
        quote_ok = quote_in_page(pages[rule.page - 1], rule.quote) if page_ok else False
        if gold_page == rule.page and quote_ok:
            correct += 1
    return correct, len(extracted_rules)


def _visit_signature(structured: dict | None) -> tuple:
    data = structured or {}
    return (
        data.get("visit_number"),
        data.get("name"),
        data.get("timing"),
        tuple(data.get("assessments") or []),
        data.get("day_start"),
        data.get("day_end"),
    )


def _score_visits(gold_rules: list[dict], extracted_rules: list[Rule], pages: list[str]) -> tuple[int, int, int]:
    gold = Counter(
        (_visit_signature(rule["structured"]), rule["page"])
        for rule in gold_rules
        if rule["type"] == "visit"
    )
    found = Counter(
        (_visit_signature(rule.structured), rule.page)
        for rule in extracted_rules
        if rule.type == "visit"
    )
    tp = sum(min(gold[key], found[key]) for key in gold.keys() | found.keys())
    fp = sum(found.values()) - tp
    fn = sum(gold.values()) - tp
    return tp, fp, fn


def run_dataset_evaluation(db: Session, data_dir: Path) -> dict:
    """Ingest every labeled PDF and compute accuracy metrics."""
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    protocols_dir = data_dir / "protocols"
    labels_dir = data_dir / "labels"

    elig_tp = elig_fp = elig_fn = 0
    visit_tp = visit_fp = visit_fn = 0
    cite_correct = cite_total = 0
    change_tp = change_fp = change_fn = 0
    exact_matches = 0
    amendments_checked = 0
    amendment_details: list[dict] = []
    per_document: list[dict] = []
    combined_changes: list[dict] = []

    for entry in manifest:
        base_file = entry["base_file"]
        amend_file = entry["amendment_file"]

        started = time.perf_counter()
        protocol = ingest_base_protocol(db, base_file, (protocols_dir / base_file).read_bytes(), is_demo=True)
        base_ms = (time.perf_counter() - started) * 1000
        base_version = get_active_version(db, protocol)
        base_pages = [(page.extract_text() or "") for page in PdfReader(str(protocols_dir / base_file)).pages]
        base_label = json.loads((labels_dir / base_file.replace(".pdf", ".json")).read_text(encoding="utf-8"))
        base_rules = db.query(Rule).filter(Rule.version_id == base_version.id).order_by(Rule.page, Rule.id).all()

        tp, fp, fn = _score_eligibility(base_label["rules"], base_rules)
        elig_tp, elig_fp, elig_fn = elig_tp + tp, elig_fp + fp, elig_fn + fn
        tp, fp, fn = _score_visits(base_label["rules"], base_rules, base_pages)
        visit_tp, visit_fp, visit_fn = visit_tp + tp, visit_fp + fp, visit_fn + fn
        correct, total = _score_citations(base_label["rules"], base_rules, base_pages)
        cite_correct, cite_total = cite_correct + correct, cite_total + total
        per_document.append(
            {
                "file": base_file,
                "protocol_number": base_label["protocol_number"],
                "kind": "base",
                "rules": len(base_rules),
                "ingestion_ms": round(base_ms, 2),
                "extraction_ms": round(base_version.extraction_ms, 2),
                "tokens": 0,
                "cost_usd": 0.0,
            }
        )

        started = time.perf_counter()
        amendment, protocol = ingest_amendment(db, protocol.id, amend_file, (protocols_dir / amend_file).read_bytes())
        amend_ms = (time.perf_counter() - started) * 1000
        amend_version = get_active_version(db, protocol)
        amend_pages = [(page.extract_text() or "") for page in PdfReader(str(protocols_dir / amend_file)).pages]
        amend_label = json.loads((labels_dir / amend_file.replace(".pdf", ".json")).read_text(encoding="utf-8"))
        amend_rules = db.query(Rule).filter(Rule.version_id == amend_version.id).order_by(Rule.page, Rule.id).all()

        tp, fp, fn = _score_eligibility(amend_label["rules"], amend_rules)
        elig_tp, elig_fp, elig_fn = elig_tp + tp, elig_fp + fp, elig_fn + fn
        tp, fp, fn = _score_visits(amend_label["rules"], amend_rules, amend_pages)
        visit_tp, visit_fp, visit_fn = visit_tp + tp, visit_fp + fp, visit_fn + fn
        correct, total = _score_citations(amend_label["rules"], amend_rules, amend_pages)
        cite_correct, cite_total = cite_correct + correct, cite_total + total

        expected = Counter(_change_key(change) for change in amend_label.get("changes", []))
        detected_rows = db.query(Change).filter(Change.amendment_id == amendment.id).all()
        detected = Counter(
            _change_key(
                {
                    "rule_type": row.rule_type,
                    "change_type": row.change_type,
                    "old_text": row.old_text,
                    "new_text": row.new_text,
                }
            )
            for row in detected_rows
        )
        tp = sum(min(expected[key], detected[key]) for key in expected.keys() | detected.keys())
        fp = sum(detected.values()) - tp
        fn = sum(expected.values()) - tp
        change_tp, change_fp, change_fn = change_tp + tp, change_fp + fp, change_fn + fn
        amendments_checked += 1
        exact = expected == detected
        exact_matches += 1 if exact else 0
        amendment_details.append(
            {
                "file": amend_file,
                "protocol_number": amend_label["protocol_number"],
                "expected": sum(expected.values()),
                "detected": sum(detected.values()),
                "true_positive": tp,
                "false_positive": fp,
                "false_negative": fn,
                "exact_match": exact,
            }
        )
        combined_changes.extend(
            {
                "file": amend_file,
                "change_type": row.change_type,
                "rule_type": row.rule_type,
                "title": row.title,
                "old_text": row.old_text,
                "new_text": row.new_text,
                "fields_changed": row.fields_changed,
                "significance": row.significance,
                "confidence": row.confidence,
            }
            for row in detected_rows
        )
        per_document.append(
            {
                "file": amend_file,
                "protocol_number": amend_label["protocol_number"],
                "kind": "amendment",
                "rules": len(amend_rules),
                "ingestion_ms": round(amend_ms, 2),
                "extraction_ms": round(amend_version.extraction_ms, 2),
                "tokens": 0,
                "cost_usd": 0.0,
                "changes": {
                    "expected": sum(expected.values()),
                    "detected": sum(detected.values()),
                    "exact_match": exact,
                },
            }
        )

    eligibility = _prf(elig_tp, elig_fp, elig_fn)
    visits = _prf(visit_tp, visit_fp, visit_fn)
    amendments = _prf(change_tp, change_fp, change_fn)
    amendments["exact_match_accuracy"] = round(exact_matches / amendments_checked, 4) if amendments_checked else 0.0
    amendments["amendments_checked"] = amendments_checked
    latency_values = [item["ingestion_ms"] for item in per_document]
    patients_count = len(json.loads((data_dir / "patients.json").read_text(encoding="utf-8")))
    total_cost = sum(item["cost_usd"] for item in per_document)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "dataset": {
            "documents": len(per_document),
            "base_protocols": len(manifest),
            "amendments": len(manifest),
            "patients": patients_count,
            "protocol_numbers": [entry["protocol_number"] for entry in manifest],
        },
        "eligibility": eligibility,
        "citation": {
            "accuracy": round(cite_correct / cite_total, 4) if cite_total else 0.0,
            "correct": cite_correct,
            "rules_checked": cite_total,
        },
        "visits": visits,
        "amendments": amendments,
        "changes": combined_changes,
        "latency_ms": {
            "median": _percentile(latency_values, 50),
            "p95": _percentile(latency_values, 95),
            "mean": round(sum(latency_values) / len(latency_values), 2) if latency_values else 0.0,
        },
        "cost": {
            "total_usd": round(total_cost, 6),
            "per_document_usd": round(total_cost / len(per_document), 6) if per_document else 0.0,
            "mode": "offline deterministic (no paid LLM calls)",
        },
        "tests": {
            "passed": None,
            "failed": None,
            "total": None,
            "pass_rate": None,
            "coverage": None,
            "note": "Run scripts/run_eval.py without --no-tests to fill test results.",
        },
        "per_document": per_document,
        "amendments_detail": amendment_details,
    }


def render_markdown(report: dict) -> str:
    """Render docs/EVALUATION.md from a real evaluation report."""
    elig = report["eligibility"]
    cites = report["citation"]
    visits = report["visits"]
    amendments = report["amendments"]
    tests = report["tests"]
    latency = report["latency_ms"]
    cost = report["cost"]
    dataset = report["dataset"]

    def pct(value) -> str:
        if value is None:
            return "not run"
        return f"{value * 100:.1f}%"

    lines = [
        "# ProtocolPilot Evaluation Report",
        "",
        "- Owner: QA Tester Agent",
        "- Generated at: " + report["generated_at"],
        "- Dataset: labeled synthetic PDFs under `backend/data/protocols` and `backend/data/labels`",
        "- Reproduce: `cd backend && python scripts/run_eval.py`",
        "",
        "All data is synthetic. These numbers come from a real run of the code on the",
        "bundled dataset. They do not prove performance on real protocols.",
        "",
        "## 1. Headline results",
        "",
        "| Metric | Result | Target | Status |",
        "| --- | --- | --- | --- |",
        f"| Eligibility extraction accuracy (exact match Jaccard) | {pct(elig['accuracy'])} | 90% or higher | {'Pass' if elig['accuracy'] >= 0.9 else 'Below target'} |",
        f"| Eligibility F1 | {pct(elig['f1'])} | 90% or higher | {'Pass' if elig['f1'] >= 0.9 else 'Below target'} |",
        f"| Citation accuracy | {pct(cites['accuracy'])} | 95% or higher | {'Pass' if cites['accuracy'] >= 0.95 else 'Below target'} |",
        f"| Visit schedule accuracy | {pct(visits['accuracy'])} | 90% or higher | {'Pass' if visits['accuracy'] >= 0.9 else 'Below target'} |",
        f"| Amendment change detection F1 | {pct(amendments['f1'])} | 90% or higher | {'Pass' if amendments['f1'] >= 0.9 else 'Below target'} |",
        f"| Amendment exact set match | {pct(amendments['exact_match_accuracy'])} | 90% or higher | {'Pass' if amendments['exact_match_accuracy'] >= 0.9 else 'Below target'} |",
        f"| Test pass rate | {pct(tests.get('pass_rate'))} | 100% | {'Pass' if tests.get('pass_rate') == 1.0 else 'Not run or failing'} |",
        f"| Test coverage | {pct(tests.get('coverage'))} | 80% or higher | {'Pass' if (tests.get('coverage') or 0) >= 0.8 else 'Not run or below target'} |",
        f"| Median document latency | {latency['median']:.1f} ms | Under 3000 ms | {'Pass' if latency['median'] < 3000 else 'Below target'} |",
        f"| P95 document latency | {latency['p95']:.1f} ms | Tracked | Info |",
        f"| Cost per document | ${cost['per_document_usd']:.4f} | $0.00 offline | Info |",
        "",
        "## 2. Dataset",
        "",
        f"- Documents: {dataset['documents']} PDFs ({dataset['base_protocols']} base protocols and {dataset['amendments']} amendments)",
        f"- Protocol numbers: {', '.join(dataset['protocol_numbers'])}",
        f"- Synthetic patients: {dataset['patients']}",
        f"- Total extracted rules: {cites['rules_checked']}",
        "",
        "Every PDF has 7 pages with the same section order: cover and background,",
        "endpoints, eligibility, visit schedule, safety rules, data rules, and site",
        "operations. The labels store the expected rules, pages, structured checks,",
        "visits, and amendment changes.",
        "",
        "## 3. Accuracy details",
        "",
        "### Eligibility extraction",
        "",
        f"- Precision: {pct(elig['precision'])}",
        f"- Recall: {pct(elig['recall'])}",
        f"- F1: {pct(elig['f1'])}",
        f"- Exact match accuracy: {pct(elig['accuracy'])}",
        f"- True positives: {elig['true_positive']}, false positives: {elig['false_positive']}, false negatives: {elig['false_negative']}",
        "",
        "A criterion counts as correct only when the type, normalized text, and",
        "structured check (field, operator, value) all match the label.",
        "",
        "### Citation accuracy",
        "",
        f"- Correct citations: {cites['correct']} of {cites['rules_checked']} rules",
        f"- Citation accuracy: {pct(cites['accuracy'])}",
        "",
        "A citation is correct only when the page matches the label and the quote",
        "appears on that PDF page. The extractor stores a quote for every rule.",
        "",
        "### Visit schedule",
        "",
        f"- Precision: {pct(visits['precision'])}",
        f"- Recall: {pct(visits['recall'])}",
        f"- F1: {pct(visits['f1'])}",
        f"- Exact match accuracy: {pct(visits['accuracy'])}",
        "",
        "A visit counts as correct only when the visit number, name, timing text,",
        "assessment list, day window, and page all match the label.",
        "",
        "### Amendment change detection",
        "",
        f"- Precision: {pct(amendments['precision'])}",
        f"- Recall: {pct(amendments['recall'])}",
        f"- F1: {pct(amendments['f1'])}",
        f"- Exact set match: {pct(amendments['exact_match_accuracy'])} across {amendments['amendments_checked']} amendments",
        f"- True positives: {amendments['true_positive']}, false positives: {amendments['false_positive']}, false negatives: {amendments['false_negative']}",
        "",
        "A change counts as correct only when the rule type, change type (added,",
        "removed, or changed), old text, and new text all match the label.",
        "",
        "| Amendment | Expected | Detected | TP | FP | FN | Exact set match |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in report["amendments_detail"]:
        lines.append(
            f"| {row['file']} | {row['expected']} | {row['detected']} | {row['true_positive']} | {row['false_positive']} | {row['false_negative']} | {'Yes' if row['exact_match'] else 'No'} |"
        )

    lines += [
        "",
        "### Detected changes",
        "",
        "| Amendment | Rule type | Change | Fields changed | Significance |",
        "| --- | --- | --- | --- | --- |",
    ]
    for change in report.get("changes", []):
        fields = ", ".join(change.get("fields_changed") or []) or "-"
        lines.append(f"| {change['file']} | {change['rule_type']} | {change['title']} | {fields} | {change['significance']} |")

    lines += [
        "",
        "## 4. Tests and coverage",
        "",
        f"- Tests passed: {tests.get('passed')} of {tests.get('total')} executed tests",
        f"- Failed: {tests.get('failed')}",
        f"- Skipped: {tests.get('skipped', 0)} (PostgreSQL and pgvector checks run in the CI Postgres job)",
        f"- Pass rate: {pct(tests.get('pass_rate'))}",
        f"- Backend coverage: {pct(tests.get('coverage'))} ({tests.get('coverage_scope', 'pytest-cov')})",
    ]
    backend = tests.get("backend")
    frontend = tests.get("frontend")
    if backend:
        lines.append(
            f"- Backend suite: {backend.get('passed')} of {backend.get('total')} passed "
            f"({pct(backend.get('pass_rate'))}), {backend.get('skipped', 0)} skipped"
        )
    if frontend:
        lines.append(
            f"- Frontend suite: {frontend.get('passed')} of {frontend.get('total')} passed "
            f"({pct(frontend.get('pass_rate'))}), {frontend.get('suites', 0)} test files"
        )
    lines += [
        "",
        "The evaluation script runs pytest with coverage and the frontend Vitest suite",
        "after the accuracy run. The same tests run in GitHub Actions CI for every pull",
        "request, including a PostgreSQL + pgvector job and a browser smoke test.",
        "",
        "## 5. Latency and cost",
        "",
        f"- Median ingestion latency per document: {latency['median']:.1f} ms",
        f"- P95 ingestion latency per document: {latency['p95']:.1f} ms",
        f"- Mean ingestion latency per document: {latency['mean']:.1f} ms",
        f"- Total tokens: 0",
        f"- Cost per document: ${cost['per_document_usd']:.4f}",
        f"- Cost mode: {cost['mode']}",
        "",
        "Latency covers the full pipeline for one document: PDF text read, extraction,",
        "RAG indexing, checklist generation, rule review flags, and the six-agent",
        "huddle. It does not include the HTTP upload overhead.",
        "",
        "The offline engine makes no paid LLM calls, so the measured cost is $0.00 per",
        "document. Provider adapters record tokens and cost when optional keys are set.",
        "",
        "### Per-document results",
        "",
        "| File | Kind | Rules | Ingestion ms | Extraction ms | Cost USD |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in report["per_document"]:
        lines.append(
            f"| {row['file']} | {row['kind']} | {row['rules']} | {row['ingestion_ms']:.1f} | {row['extraction_ms']:.2f} | {row['cost_usd']:.4f} |"
        )

    lines += [
        "",
        "## 6. What these numbers mean and what they do not",
        "",
        "- The synthetic dataset uses clear section headings and consistent wording.",
        "  Real protocols vary much more, so real-world accuracy will be lower.",
        "- The extractor is deterministic on purpose. Results are repeatable and easy",
        "  to audit, but unusual wording can be missed or marked for human review.",
        "- A 100% result on this small labeled set shows that the pipeline, parser,",
        "  citation checks, and amendment matcher work as designed. It is not a claim",
        "  that the system is ready for clinical use without more validation.",
        "",
        "## 7. Raw data",
        "",
        "- JSON report: `docs/eval_results.json`",
        "- Copy used by the API: `backend/data/eval/latest.json`",
        "- Labels: `backend/data/labels/*.json`",
        "- Synthetic PDFs: `backend/data/protocols/*.pdf`",
        "",
    ]
    return "\n".join(lines)
