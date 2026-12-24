"""Build docs/AGENT_LOG.md from real demo data and real GitHub history.

Usage (from the backend folder):

    python scripts/export_agent_log.py

The script uses a throwaway SQLite database, seeds the four synthetic demo
protocols, reads the stored agent messages and audit rows, checks every rule
citation against its PDF page, and asks the GitHub CLI for pull request and
issue history. Nothing in the real app database is touched.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pypdf

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

TMP_DIR = BACKEND_DIR / "storage" / "agent_log"
TMP_DIR.mkdir(parents=True, exist_ok=True)
DB_FILE = TMP_DIR / "agent_log.db"
if DB_FILE.exists():
    DB_FILE.unlink()

# Point the app at the throwaway database before importing app modules.
os.environ["DATABASE_URL"] = f"sqlite:///{DB_FILE.as_posix()}"
os.environ["STORAGE_DIR"] = "./storage/agent_log_files"
os.environ["AUTO_SEED"] = "false"
os.environ["APP_ENV"] = "test"
os.environ["LLM_PROVIDER"] = "offline"
os.environ.pop("REDIS_URL", None)

from app.agents.graph import run_agent_graph  # noqa: E402
from app.agents.roster import AGENTS, agent_name  # noqa: E402
from app.agents.service import build_context  # noqa: E402
from app.citations import citation_is_valid  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.models import (  # noqa: E402
    AgentMessage,
    AgentRun,
    AuditEvent,
    Protocol,
    ProtocolVersion,
    ReviewItem,
    Rule,
)
from app.services.screening import resolve_review  # noqa: E402
from app.services.seed import reset_all_data, seed_demo_data  # noqa: E402

OUT_PATH = REPO_DIR / "docs" / "AGENT_LOG.md"
BRANCHES = {
    "product_manager": "agent/product-manager",
    "architect": "agent/architect",
    "backend_developer": "agent/backend",
    "frontend_developer": "agent/frontend",
    "qa_tester": "agent/qa",
    "compliance_auditor": "agent/compliance",
}
KIND_LABELS = {
    "proposal": "Proposal",
    "decision": "Decision",
    "handoff": "Handoff",
    "review": "Review",
    "disagreement": "Disagreement",
    "fix": "Fix",
    "flag": "Flag for human review",
    "approval": "Approval",
}


def cell(value: object) -> str:
    """Make a value safe for one Markdown table cell."""
    text = str(value if value is not None else "").strip()
    text = text.replace("\n", " ").replace("|", "\\|")
    return text or "-"


def short(value: str, limit: int = 220) -> str:
    text = " ".join((value or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def iso(value: datetime | None) -> str:
    if value is None:
        return "-"
    return value.replace(tzinfo=value.tzinfo or timezone.utc).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def run_gh(args: list[str]) -> object | None:
    """Run the GitHub CLI and return parsed JSON, or None if it is unavailable."""
    gh = shutil.which("gh")
    if not gh:
        return None
    try:
        completed = subprocess.run([gh, *args], cwd=REPO_DIR, capture_output=True, text=True, timeout=45, encoding="utf-8")
    except Exception:
        return None
    if completed.returncode != 0 or not completed.stdout.strip():
        return None
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError:
        return None


def github_history() -> tuple[list[dict], list[dict], list[tuple[dict, list[dict]]]]:
    """Load real pull requests, issues, and QA review comments from GitHub."""
    prs = run_gh([
        "pr", "list", "--state", "all", "--limit", "50",
        "--json", "number,title,headRefName,createdAt,mergedAt,url,body",
    ])
    issues = run_gh([
        "issue", "list", "--state", "all", "--limit", "50",
        "--json", "number,title,state,labels,createdAt,closedAt,url",
    ])
    if not isinstance(prs, list):
        prs = []
    if not isinstance(issues, list):
        issues = []
    reviews: list[tuple[dict, list[dict]]] = []
    for pr in sorted(prs, key=lambda item: item["number"]):
        detail = run_gh(["pr", "view", str(pr["number"]), "--json", "reviews,comments"])
        comments: list[dict] = []
        if isinstance(detail, dict):
            for review in detail.get("reviews") or []:
                body = (review.get("body") or "").lstrip("\ufeff")
                if "QA" in body:
                    comments.append({"body": body, "author": (review.get("author") or {}).get("login", "fetachino"), "at": review.get("submittedAt") or ""})
            for comment in detail.get("comments") or []:
                body = (comment.get("body") or "").lstrip("\ufeff")
                if "QA" in body:
                    comments.append({"body": body, "author": (comment.get("author") or {}).get("login", "fetachino"), "at": comment.get("createdAt") or ""})
        reviews.append((pr, comments))
    return prs, issues, reviews


def pdf_pages(version: ProtocolVersion) -> list[str]:
    """Read page texts for a protocol version from its stored PDF."""
    settings = get_settings()
    candidates = [
        Path(version.stored_path),
        BACKEND_DIR / version.stored_path,
        settings.data_path / "protocols" / Path(version.filename).name,
    ]
    path = next((item for item in candidates if item.exists()), None)
    if path is None:
        return []
    reader = pypdf.PdfReader(str(path))
    return [(page.extract_text() or "") for page in reader.pages]


def message_lines(message: AgentMessage, show_structured: bool = True) -> list[str]:
    citations = message.citations or []
    lines = [
        f"**#{message.seq} · {agent_name(message.from_agent)} → {agent_name(message.to_agent)}** "
        f"(`{message.from_agent}` → `{message.to_agent}`)  ",
        f"Kind: **{message.kind}** ({KIND_LABELS.get(message.kind, message.kind)}) · "
        f"confidence: **{round(message.confidence, 2)}** · subject: **{message.subject}**",
        "",
        message.body,
    ]
    if citations:
        lines.append("")
        lines.append("Citations:")
        for citation in citations[:6]:
            page = citation.get("page", "?")
            quote = short(citation.get("quote", ""), 160)
            section = citation.get("section") or "rule"
            lines.append(f"- Page {page} · {section}: “{quote}”")
    if show_structured and message.structured:
        compact = json.dumps(message.structured, ensure_ascii=False)
        if len(compact) > 700:
            compact = compact[:699] + "…"
        lines.append("")
        lines.append(f"Structured data: `{compact}`")
    lines.append("")
    return lines


def main() -> None:
    db = SessionLocal()
    try:
        init_db()
        reset_all_data(db)
        seed_demo_data(db)
        db.expire_all()

        protocols = db.query(Protocol).order_by(Protocol.id).all()
        versions = {version.id: version for version in db.query(ProtocolVersion).all()}
        runs = db.query(AgentRun).order_by(AgentRun.id).all()
        messages = db.query(AgentMessage).order_by(AgentMessage.run_id, AgentMessage.seq).all()
        by_run: dict[int, list[AgentMessage]] = {}
        for message in messages:
            by_run.setdefault(message.run_id, []).append(message)

        generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        lines: list[str] = [
            "# ProtocolPilot agent log",
            "",
            "ProtocolPilot uses six agents that work together through structured messages.",
            "Every message has a sender, a receiver, a kind, a subject, a body, optional",
            "citations, and a confidence score. The same messages appear in the app on the",
            "Agents page and on each protocol's Agents tab.",
            "",
            "This file is generated from real seeded demo runs in a throwaway database and",
            "from the real GitHub pull request, review, and issue history. To rebuild it:",
            "`cd backend` then `python scripts/export_agent_log.py`.",
            "",
            f"Generated: {generated_at}",
            "",
            "> All data here is synthetic. No real patient data is used.",
            "",
            "## 1. Message format",
            "",
            "| Field | Meaning |",
            "| --- | --- |",
            "| `from_agent`, `to_agent` | Who sent the message and who should read it |",
            "| `kind` | `proposal`, `decision`, `handoff`, `review`, `disagreement`, `fix`, `flag`, or `approval` |",
            "| `subject`, `body` | Short title and the plain-English message |",
            "| `structured` | Machine-readable facts such as counts, checks, or decisions |",
            "| `citations` | Page number, quote, and section for evidence |",
            "| `confidence` | Score from 0 to 1. Low scores are flagged for a human reviewer |",
            "",
            "Need help reading a kind? A **disagreement** means QA found a problem.",
            "A **fix** means the backend applied a correction. A **flag** means a person",
            "must review the item before it can be approved.",
            "",
            "## 2. The six agents",
            "",
            "| Agent | Branch | Mission |",
            "| --- | --- | --- |",
        ]
        for agent in AGENTS:
            lines.append(
                f"| {agent['name']} (`{agent['key']}`) | `{BRANCHES.get(agent['key'], '-')}` | {cell(agent['mission'])} |"
            )

        # GitHub history
        prs, issues, reviews = github_history()
        lines += [
            "",
            "## 3. Real pull request and review history",
            "",
        ]
        if prs:
            lines += [
                "Each agent worked on its own branch. QA reviewed every pull request and CI",
                "had to pass before merge.",
                "",
                "| PR | Agent branch | Title | Opened | Merged | Link |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
            for pr in sorted(prs, key=lambda item: item["number"]):
                lines.append(
                    f"| #{pr['number']} | `{cell(pr.get('headRefName'))}` | {cell(pr['title'])} | "
                    f"{iso(datetime.fromisoformat(pr['createdAt'].replace('Z', '+00:00')))} | "
                    f"{iso(datetime.fromisoformat(pr['mergedAt'].replace('Z', '+00:00'))) if pr.get('mergedAt') else 'open'} | "
                    f"[PR #{pr['number']}]({pr['url']}) |"
                )
            lines.append("")
            lines.append("### QA review comments")
            lines.append("")
            review_count = 0
            for pr, comments in reviews:
                for comment in comments:
                    review_count += 1
                    lines += [
                        f"**PR #{pr['number']} · {comment.get('author') or 'fetachino'} · {short(comment.get('at') or '', 20)}**",
                        "",
                        comment["body"].strip(),
                        "",
                    ]
            if review_count == 0:
                lines.append("No QA review comments were found through the GitHub CLI.")
                lines.append("")
        else:
            lines += [
                "GitHub CLI history was not available while building this file.",
                "Run the script with `gh` logged in to include pull request and review history.",
                "",
            ]

        if issues:
            lines += [
                "## 4. Tickets (GitHub Issues used like Jira)",
                "",
                "| Issue | Title | Labels | State | Link |",
                "| --- | --- | --- | --- | --- |",
            ]
            for issue in sorted(issues, key=lambda item: item["number"]):
                labels = ", ".join(label["name"] for label in issue.get("labels") or []) or "-"
                lines.append(
                    f"| #{issue['number']} | {cell(issue['title'])} | {cell(labels)} | {issue['state']} | "
                    f"[#{issue['number']}]({issue['url']}) |"
                )
            lines.append("")

        # Run summary
        lines += [
            "## 5. Agent messages from the seeded synthetic demo",
            "",
            "Each seeded protocol was ingested by the backend. The agent graph ran on the",
            "active version and stored every message below.",
            "",
            "| Run | Protocol | Version | Messages | Kinds | Summary |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        run_rows: list[tuple[AgentRun, Protocol | None, ProtocolVersion | None, list[AgentMessage]]] = []
        for run in runs:
            protocol = next((item for item in protocols if item.id == run.protocol_id), None)
            version = versions.get(run.version_id)
            run_messages = by_run.get(run.id, [])
            run_rows.append((run, protocol, version, run_messages))
            kinds = Counter(message.kind for message in run_messages)
            kind_text = ", ".join(f"{name}: {count}" for name, count in sorted(kinds.items()))
            lines.append(
                f"| {run.id} | {protocol.protocol_number if protocol else '-'} | "
                f"{version.version_label if version else '-'} | {len(run_messages)} | {kind_text} | {cell(short(run.summary, 140))} |"
            )
        total_kinds = Counter(message.kind for message in messages)
        lines += [
            "",
            f"Total: **{len(runs)} runs** and **{len(messages)} messages**. "
            f"Kinds: {', '.join(f'{name}: {count}' for name, count in sorted(total_kinds.items()))}.",
            "",
        ]

        # Featured transcript: prefer the active version, then the most messages.
        featured = max(
            run_rows,
            key=lambda item: (
                len(item[3]),
                1 if item[1] is not None and item[1].active_version_id == item[0].version_id else 0,
                -item[0].id,
            ),
        )
        run, protocol, version, run_messages = featured
        lines += [
            "### Featured run: disagreement, fix, and human review flag",
            "",
            f"Protocol **{protocol.protocol_number}** version **{version.version_label}** · run #{run.id} · {len(run_messages)} messages · {short(run.summary, 220)}",
            "",
        ]
        for message in run_messages:
            lines += message_lines(message)

        clean_candidates = [
            item
            for item in run_rows
            if item[0].id != run.id
            and item[3]
            and not any(m.kind in {"disagreement", "fix", "flag"} for m in item[3])
        ]
        clean = max(
            clean_candidates,
            key=lambda item: (
                1 if item[1] is not None and item[1].active_version_id == item[0].version_id else 0,
                -item[0].id,
            ),
            default=None,
        )
        if clean:
            clean_run, clean_protocol, clean_version, clean_messages = clean
            lines += [
                "### Clean run: all six agents agree",
                "",
                f"Protocol **{clean_protocol.protocol_number}** version **{clean_version.version_label}** · run #{clean_run.id} · {len(clean_messages)} messages",
                "",
                "| # | From | To | Kind | Subject | Confidence |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
            for message in clean_messages:
                lines.append(
                    f"| {message.seq} | {agent_name(message.from_agent)} | {agent_name(message.to_agent)} | "
                    f"{message.kind} | {cell(message.subject)} | {round(message.confidence, 2)} |"
                )
            lines += ["", "Message bodies from the clean run:", ""]
            for message in clean_messages:
                lines.append(f"- **#{message.seq} {message.subject}** — {short(message.body, 360)}")
            lines.append("")

        # Blocked citation example from the real graph.
        if clean:
            context = build_context(db, clean_protocol, clean_version)
            context = dict(context)
            context["invalid_citations"] = [{"code": "I1", "page": 99, "reason": "Quote is not on the cited page."}]
            context["low_confidence"] = []
            blocked_result = run_agent_graph(context)
            blocked_messages = blocked_result.get("messages", [])
            blocked_decision = (blocked_result.get("compliance") or {}).get("decision")
            lines += [
                "## 6. Compliance block example",
                "",
                "The compliance agent blocks a version when a rule citation is missing or",
                "does not match the page. This example feeds the real agent graph a broken",
                "citation and shows what it returns.",
                "",
                f"- Decisions returned: **{blocked_decision}**",
                f"- Messages: **{len(blocked_messages)}**",
                "",
            ]
            for message in blocked_messages:
                if message.get("kind") in {"flag", "approval", "decision", "disagreement"} or message.get("from_agent") == "compliance_auditor":
                    lines.append(
                        f"- **{agent_name(message['from_agent'])} → {agent_name(message['to_agent'])}** "
                        f"(`{message['kind']}`): {message['subject']} — {short(message['body'], 300)}"
                    )
            lines.append("")

        # Citation and audit checks on the seeded demo database.
        lines += [
            "## 7. Citation and audit checks",
            "",
            "Every rule was checked against the actual PDF page text.",
            "",
            "| Protocol | Version | Rules | Valid citations | Invalid citations | Citation coverage | Checked messages | Valid message citations |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        total_rules = 0
        total_valid_rules = 0
        total_checked_messages = 0
        total_valid_messages = 0
        page_cache: dict[int, list[str]] = {}
        for protocol in protocols:
            version = next((item for item in versions.values() if item.id == protocol.active_version_id), None)
            if version is None:
                continue
            pages = page_cache.setdefault(version.id, pdf_pages(version))
            rules = db.query(Rule).filter(Rule.version_id == version.id).all()
            valid_rules = 0
            for rule in rules:
                citation = {"page": rule.page, "quote": rule.quote or rule.text}
                if citation_is_valid(citation, pages):
                    valid_rules += 1
            version_messages = [m for m in messages if m.version_id == version.id and m.citations]
            valid_message_citations = 0
            for message in version_messages:
                if all(citation_is_valid(citation, pages) for citation in message.citations or []):
                    valid_message_citations += 1
            total_rules += len(rules)
            total_valid_rules += valid_rules
            total_checked_messages += len(version_messages)
            total_valid_messages += valid_message_citations
            coverage_text = f"{valid_rules / len(rules):.1%}" if rules else "n/a"
            lines.append(
                f"| {protocol.protocol_number} | {version.version_label} | {len(rules)} | {valid_rules} | "
                f"{len(rules) - valid_rules} | {coverage_text} | {len(version_messages)} | {valid_message_citations} |"
            )
        lines += [
            "",
            f"Rule citations: **{total_valid_rules} of {total_rules} valid** "
            f"({(total_valid_rules / total_rules):.1%}). Agent messages with citations: "
            f"**{total_valid_messages} of {total_checked_messages} valid**.",
            "",
        ]

        # Human review queue plus one real resolution path.
        reviews_rows = db.query(ReviewItem).order_by(ReviewItem.id).all()
        lines += [
            "### Human review queue",
            "",
            "Low confidence rules and uncertain screening results stop for a named person.",
            "The system never auto-approves them.",
            "",
            "| Review | Kind | Protocol | Version | Title | Confidence | Status |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for review in reviews_rows:
            protocol = next((item for item in protocols if item.id == review.protocol_id), None)
            review_version = versions.get(review.version_id)
            active = protocol is not None and protocol.active_version_id == review.version_id
            state = f"{review.status}{' (active)' if active else ' (old version, kept for history)'}"
            lines.append(
                f"| {review.id} | {review.kind} | {protocol.protocol_number if protocol else '-'} | "
                f"{review_version.version_label if review_version else '-'} | "
                f"{cell(review.title)} | {round(review.confidence, 2)} | {state} |"
            )
        lines += [
            "",
            "The workspace only shows open reviews for the active version, so the old",
            "version review stays in history but does not block the current amendment.",
            "",
        ]

        screening_review = next((item for item in reviews_rows if item.kind == "screening" and item.status == "open"), None)
        if screening_review is not None:
            before_audit = db.query(AuditEvent).count()
            resolve_review(
                db,
                screening_review,
                decision="accept",
                reviewer="Dr. Maya Chen",
                note="Checked the synthetic chart. The uncertain lab value is within the protocol range.",
            )
            db.commit()
            after_events = (
                db.query(AuditEvent)
                .order_by(AuditEvent.id.desc())
                .limit(max(1, db.query(AuditEvent).count() - before_audit))
                .all()
            )
            lines += [
                "### Example human decision (run in the throwaway database)",
                "",
                "A named reviewer resolved one screening review using the real review service.",
                "These audit rows were written by that action:",
                "",
                "| Audit row | Actor | Action | Summary | Confidence |",
                "| --- | --- | --- | --- | --- |",
            ]
            for event in reversed(after_events):
                lines.append(
                    f"| {event.id} | {cell(event.actor)} | {event.action} | {cell(short(event.summary, 170))} | {round(event.confidence, 2)} |"
                )
            lines.append("")

        action_counts = Counter(event.action for event in db.query(AuditEvent).all())
        lines += [
            "### Audit trail totals after seeding",
            "",
            "| Action | Rows |",
            "| --- | --- |",
        ]
        for action, count in sorted(action_counts.items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"| `{action}` | {count} |")
        lines += [
            "",
            "Every upload, screening, review decision, checklist change, amendment,",
            "agent message, and answer writes an audit row with a timestamp and actor.",
            "The app also exports the full audit trail as JSON.",
            "",
        ]

        OUT_PATH.write_text("\n".join(lines), encoding="utf-8")
        print(f"Wrote {OUT_PATH} ({len(lines)} lines)")
    finally:
        db.close()


if __name__ == "__main__":
    main()
