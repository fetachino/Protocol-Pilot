"""Run the full evaluation on the labeled synthetic dataset.

Usage (from the backend folder):

    python scripts/run_eval.py              # accuracy + pytest + coverage
    python scripts/run_eval.py --no-tests   # accuracy only

Writes:
    docs/EVALUATION.md
    docs/eval_results.json
    backend/data/eval/latest.json
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _prepare_environment() -> Path:
    eval_dir = BACKEND_DIR / "storage" / "eval"
    shutil.rmtree(eval_dir, ignore_errors=True)
    eval_dir.mkdir(parents=True, exist_ok=True)
    db_path = eval_dir / "eval.db"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    os.environ["STORAGE_DIR"] = str(eval_dir / "storage")
    os.environ["AUTO_SEED"] = "false"
    os.environ["APP_ENV"] = "evaluation"
    os.environ["PYTHONIOENCODING"] = "utf-8"
    return eval_dir


def _run_frontend_tests(eval_dir: Path) -> dict | None:
    """Run the Vitest suite with a JSON report when Node and frontend files exist."""
    frontend_dir = REPO_DIR / "frontend"
    vitest_entry = frontend_dir / "node_modules" / "vitest" / "vitest.mjs"
    node = shutil.which("node")
    if not (frontend_dir / "package.json").exists() or not vitest_entry.exists() or not node:
        return None
    report_path = eval_dir / "frontend-vitest.json"
    if report_path.exists():
        report_path.unlink()
    env = os.environ.copy()
    env["NODE_NO_WARNINGS"] = "1"
    command = [node, str(vitest_entry), "run", "--reporter=json", f"--outputFile={report_path}"]
    completed = subprocess.run(command, cwd=frontend_dir, env=env, capture_output=True, text=True)
    if not report_path.exists():
        print(completed.stdout[-800:])
        print(completed.stderr[-800:])
        return {"available": False, "note": "Vitest did not write a JSON report."}
    data = json.loads(report_path.read_text(encoding="utf-8"))
    total = int(data.get("numTotalTests", 0))
    passed = int(data.get("numPassedTests", 0))
    failed = int(data.get("numFailedTests", 0))
    skipped = int(data.get("numPendingTests", 0)) + int(data.get("numTodoTests", 0))
    executed = total - skipped
    pass_rate = round(passed / executed, 4) if executed else 0.0
    return {
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "total": executed,
        "pass_rate": pass_rate,
        "suites": int(data.get("numTotalTestSuites", 0)),
        "note": "Vitest + Testing Library on the frontend.",
    }


def _run_tests(eval_dir: Path) -> dict:
    junit_path = eval_dir / "junit.xml"
    coverage_path = eval_dir / "coverage.json"
    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": "sqlite:///./storage/test_protocolpilot.db",
            "STORAGE_DIR": "./storage/test",
            "AUTO_SEED": "false",
            "APP_ENV": "test",
            "PYTHONIOENCODING": "utf-8",
        }
    )
    command = [
        sys.executable,
        "-m",
        "pytest",
        "tests",
        "-q",
        "--cov=app",
        f"--cov-report=json:{coverage_path}",
        f"--junitxml={junit_path}",
    ]
    completed = subprocess.run(command, cwd=BACKEND_DIR, env=env, capture_output=True, text=True)
    print(completed.stdout.strip().splitlines()[-1] if completed.stdout.strip() else "pytest finished")
    if completed.returncode not in (0, 1):
        print(completed.stderr[-1200:])
        raise SystemExit(f"pytest could not run (exit {completed.returncode})")
    if not junit_path.exists():
        raise SystemExit("pytest did not write a JUnit report.")

    tests = failures = errors = skipped = 0
    root = ET.parse(junit_path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    for suite in suites:
        tests += int(suite.attrib.get("tests", 0))
        failures += int(suite.attrib.get("failures", 0))
        errors += int(suite.attrib.get("errors", 0))
        skipped += int(suite.attrib.get("skipped", 0))
    # Skipped tests are PostgreSQL-only checks that do not run on SQLite.
    executed = tests - skipped
    passed = executed - failures - errors
    pass_rate = round(passed / executed, 4) if executed else 0.0

    coverage = None
    if coverage_path.exists():
        data = json.loads(coverage_path.read_text(encoding="utf-8"))
        coverage = round(float(data.get("totals", {}).get("percent_covered", 0.0)) / 100, 4)

    backend = {
        "passed": passed,
        "failed": failures + errors,
        "skipped": skipped,
        "total": executed,
        "pass_rate": pass_rate,
        "coverage": coverage,
        "note": "pytest with pytest-cov on the backend test suite. Skipped tests are PostgreSQL and pgvector checks that run in the CI Postgres job.",
    }

    frontend = _run_frontend_tests(eval_dir)
    if frontend and frontend.get("total", 0) > 0:
        total = executed + frontend["total"]
        total_passed = passed + frontend["passed"]
        total_failed = failures + errors + frontend["failed"]
        total_skipped = skipped + frontend.get("skipped", 0)
        combined_rate = round(total_passed / total, 4) if total else 0.0
        print(f"{total_passed}/{total} tests passed across backend and frontend")
        return {
            "passed": total_passed,
            "failed": total_failed,
            "skipped": total_skipped,
            "total": total,
            "pass_rate": combined_rate,
            "coverage": coverage,
            "coverage_scope": "Backend Python app, measured by pytest-cov.",
            "backend": backend,
            "frontend": frontend,
            "note": "Combined backend pytest and frontend Vitest suites.",
        }

    backend["note"] = "pytest with pytest-cov on the backend test suite. Frontend tests were not run."
    return backend


def main() -> None:
    run_tests = "--no-tests" not in sys.argv
    eval_dir = _prepare_environment()

    # Import after env vars are set so the app uses the isolated evaluation DB.
    from app.config import get_settings
    from app.db import SessionLocal, init_db
    from app.services.evaluation import render_markdown, run_dataset_evaluation

    init_db()
    settings = get_settings()
    with SessionLocal() as db:
        report = run_dataset_evaluation(db, settings.data_path)

    if run_tests:
        report["tests"] = _run_tests(eval_dir)
    else:
        report["tests"]["note"] = "Tests were skipped with --no-tests."

    report_json = json.dumps(report, indent=2)
    (BACKEND_DIR / "data" / "eval").mkdir(parents=True, exist_ok=True)
    (BACKEND_DIR / "data" / "eval" / "latest.json").write_text(report_json, encoding="utf-8")
    (REPO_DIR / "docs" / "eval_results.json").write_text(report_json, encoding="utf-8")
    (REPO_DIR / "docs" / "EVALUATION.md").write_text(render_markdown(report), encoding="utf-8")

    print("\nEvaluation summary")
    print(f"  Eligibility accuracy: {report['eligibility']['accuracy']:.1%} (F1 {report['eligibility']['f1']:.1%})")
    print(f"  Citation accuracy:    {report['citation']['accuracy']:.1%} ({report['citation']['correct']}/{report['citation']['rules_checked']})")
    print(f"  Visit accuracy:       {report['visits']['accuracy']:.1%} (F1 {report['visits']['f1']:.1%})")
    print(f"  Amendment change F1:  {report['amendments']['f1']:.1%} (exact set {report['amendments']['exact_match_accuracy']:.1%})")
    print(f"  Median latency:       {report['latency_ms']['median']:.1f} ms")
    print(f"  Cost per document:    ${report['cost']['per_document_usd']:.4f}")
    if run_tests:
        print(f"  Tests:                {report['tests']['passed']}/{report['tests']['total']} passed ({report['tests']['pass_rate']:.1%})")
        print(f"  Coverage:             {(report['tests']['coverage'] or 0):.1%}")
    print("Wrote docs/EVALUATION.md, docs/eval_results.json, and backend/data/eval/latest.json")


if __name__ == "__main__":
    main()
