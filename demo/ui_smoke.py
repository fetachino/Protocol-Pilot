"""End-to-end browser smoke test for the ProtocolPilot demo.

Run it against a live backend (port 8000) and the static frontend (port 3000).
It uses the installed Chrome browser, so no extra browser download is needed.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

REPO = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:3000"
API = "http://127.0.0.1:8000"
# Use Chrome when it is installed (local runs). Else use Playwright's bundled Chromium.
WINDOWS_CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
CHROME = os.environ.get("PLAYWRIGHT_CHROME_PATH") or (WINDOWS_CHROME if Path(WINDOWS_CHROME).exists() else None)
SCREENS = REPO / "demo" / "raw" / "screens"
SCREENS.mkdir(parents=True, exist_ok=True)


def reset_demo() -> None:
    request = urllib.request.Request(f"{API}/api/demo/reset", method="POST", data=b"")
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
        if payload.get("status") != "ok":
            raise RuntimeError(f"Reset failed: {payload}")


def shot(page, name: str, full: bool = False) -> None:
    page.screenshot(path=str(SCREENS / f"{name}.png"), full_page=full)


def main() -> int:
    reset_demo()
    console_errors: list[str] = []
    page_errors: list[str] = []
    steps: list[str] = []

    with sync_playwright() as p:
        launch_options = {"headless": True, "args": ["--force-color-profile=srgb"]}
        if CHROME:
            launch_options["executable_path"] = CHROME
        browser = p.chromium.launch(**launch_options)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, locale="en-US")
        page = context.new_page()
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        # 1. Home
        page.goto(f"{BASE}/", wait_until="networkidle")
        expect(page.locator(".api-pill")).to_contain_text("Live API connected")
        expect(page.locator(".protocol-card")).to_have_count(4)
        expect(page.locator("#demo-user-select")).to_have_value("coordinator")
        expect(page.locator(".session-note")).to_contain_text("upload, screen")
        expect(page.get_by_role("heading", name=re.compile("Protocols read"))).to_be_visible()
        favicon = page.locator('link[rel="icon"]').first.get_attribute("href") or ""
        assert "favicon.svg" in favicon, f"favicon link missing: {favicon}"
        favicon_status = context.request.get(f"{BASE}{favicon}").status
        assert favicon_status == 200, f"favicon returned {favicon_status}"
        shot(page, "01-home", full=False)
        shot(page, "01-home-full", full=True)
        steps.append("home loaded with 4 protocols and live API")

        # 2. Upload a fresh base protocol
        page.set_input_files("#protocol-file-input", str(REPO / "backend" / "data" / "protocols" / "HT-301_v1.0.pdf"))
        expect(page.locator(".dropzone-file")).to_contain_text("HT-301_v1.0.pdf")
        page.get_by_role("button", name=re.compile("Upload and extract")).click()
        page.wait_for_url(re.compile(r"/protocols/\d+/$"), timeout=30000)
        page.wait_for_load_state("networkidle")
        protocol_id = int(re.search(r"/protocols/(\d+)/", page.url).group(1))
        expect(page.locator("h1.workspace-title")).to_contain_text("GLX-301")
        expect(page.locator(".workspace-meta")).to_contain_text("v1.0 Original")
        expect(page.locator(".workspace-stat").first).to_contain_text("30")
        expect(page.locator(".snapshot-bar")).to_have_count(0)
        shot(page, "02-workspace-overview", full=False)
        steps.append(f"uploaded HT-301 base protocol id={protocol_id}")

        # 3. Screen all patients
        page.get_by_role("button", name="Screen 12 patients").click()
        expect(page.locator("#workspace-feedback")).to_contain_text("Screening complete", timeout=30000)
        expect(page.locator(".patient-card")).to_have_count(12)
        first_card = page.locator(".patient-card").first
        expect(first_card).to_contain_text("SYN-001")
        expect(first_card).to_contain_text("Needs human review")
        first_card.locator("summary").click()
        expect(first_card.locator(".check-row")).to_have_count(14)
        expect(first_card).to_contain_text("Investigator believes")
        shot(page, "03-patients-screened", full=False)
        steps.append("screened 12 patients, SYN-001 flagged for human review")

        # 4. Resolve the screening review as the demo reviewer
        page.locator("#demo-user-select").select_option("reviewer")
        expect(page.locator(".session-note")).to_contain_text("resolve clinical reviews")
        page.locator("#tab-reviews").click()
        expect(page.locator(".review-card")).to_have_count(2)
        screening_card = page.locator(".review-card", has_text="SYN-001 needs human review")
        screening_card.locator("textarea").fill("Investigator confirmed adherence is likely.")
        screening_card.get_by_role("button", name="Accept and resolve").click()
        expect(page.locator("#workspace-feedback")).to_contain_text("Review resolved", timeout=15000)
        expect(page.locator(".review-card")).to_have_count(1)
        shot(page, "04-reviews", full=False)
        steps.append("resolved SYN-001 screening review with a named reviewer")

        # 5. Switch back to the coordinator and tick a checklist item
        page.locator("#demo-user-select").select_option("coordinator")
        expect(page.locator(".session-note")).to_contain_text("upload, screen")
        page.locator("#tab-checklist").click()
        first_check = page.locator(".check-item").first
        first_check.locator(".check-toggle").click()
        expect(page.locator("#workspace-feedback")).to_contain_text("Marked", timeout=15000)
        expect(page.locator(".check-item-done")).to_have_count(1)
        expect(page.locator(".workspace-stat").nth(2)).to_contain_text("1/")
        shot(page, "05-checklist", full=False)
        steps.append("ticked checklist item and saw audit-backed save")

        # 6. Upload amendment
        page.locator("#tab-amendments").click()
        page.set_input_files(
            "#amendment-file-input",
            str(REPO / "backend" / "data" / "protocols" / "HT-301_v2.0_amendment.pdf"),
        )
        page.get_by_role("button", name=re.compile("Compare amendment")).click()
        expect(page.locator("#workspace-feedback")).to_contain_text("Amendment compared", timeout=30000)
        expect(page.locator(".change-card")).to_have_count(8)
        expect(page.locator(".workspace-meta")).to_contain_text("v2.0 Amendment 1")
        expect(page.locator(".panel-card").first).to_contain_text("8 changes found: 2 added, 0 removed, 6 changed.")
        shot(page, "06-amendments", full=False)
        steps.append("uploaded amendment and detected 8 changes")

        # 7. Agent huddle tab
        page.locator("#tab-agents").click()
        expect(page.locator(".agent-message")).to_have_count(9)
        expect(page.locator(".agent-message-disagreement")).to_have_count(1)
        expect(page.locator(".agent-message-fix")).to_have_count(1)
        expect(page.locator(".thread")).to_contain_text("Block auto-approval for I8")
        shot(page, "07-agents-tab", full=False)
        steps.append("agent transcript shows disagreement and fix")

        # 8. Audit tab and export
        page.locator("#tab-audit").click()
        expect(page.locator(".audit-row").first).to_be_visible()
        audit_count = page.locator(".audit-row").count()
        assert audit_count > 20, f"expected many audit rows, got {audit_count}"
        audit_text = page.locator(".audit-list").inner_text()
        for action in ("checklist_updated", "review_resolved", "amendment_diffed", "screening_run", "compliance_decision"):
            assert action in audit_text, f"missing audit action {action}"
        with page.expect_download() as download_info:
            page.get_by_role("button", name=re.compile("Export audit JSON")).click()
        download = download_info.value
        export_path = SCREENS / "audit-export.json"
        download.save_as(str(export_path))
        exported = json.loads(export_path.read_text(encoding="utf-8"))
        assert len(exported["events"]) >= 20, "audit export is too small"
        shot(page, "08-audit", full=False)
        steps.append(f"audit trail has {audit_count} rows and exports JSON")

        # 9. Ask tab: one grounded answer, one honest refusal
        page.locator("#tab-ask").click()
        page.get_by_role("button", name="What is the HbA1c range?").click()
        expect(page.locator(".answer-block")).to_contain_text("7.0% and 10.5%", timeout=15000)
        expect(page.locator(".answer-block")).to_contain_text("Page 3")
        expect(page.locator(".answer-block")).to_contain_text("Answer found")
        shot(page, "09-ask", full=False)
        page.get_by_role("button", name="Who should sites call for cash reimbursement?").click()
        expect(page.locator(".answer-block")).to_contain_text("Not found", timeout=15000)
        expect(page.locator(".answer-block")).to_contain_text("No clear source")
        steps.append("ask returned a cited answer and an honest not-found refusal")

        # 10. Agents page
        page.goto(f"{BASE}/agents/", wait_until="networkidle")
        expect(page.locator(".roster-card")).to_have_count(6)
        expect(page.get_by_role("heading", name=re.compile("Six specialists"))).to_be_visible()
        expect(page.locator(".flow-step")).to_have_count(7)
        expect(page.locator(".agent-message").first).to_be_visible(timeout=15000)
        shot(page, "10-agents-page", full=False)
        shot(page, "10-agents-page-full", full=True)
        steps.append("agents page renders roster and transcript")

        # 11. About page
        page.goto(f"{BASE}/about/", wait_until="networkidle")
        expect(page.locator(".stack-card")).to_have_count(8)
        about_text = page.locator("main").inner_text()
        for phrase in (
            "Python + SQL",
            "React + TypeScript",
            "FastAPI",
            "LangGraph + LangChain",
            "AWS",
            "Databricks + Unity Catalog",
            "PostgreSQL, Docker, Kubernetes, GitHub Actions",
            "OpenAI, Azure OpenAI, Anthropic, Bedrock",
            "Tools used",
            "Eligibility extraction accuracy",
            "100.0%",
        ):
            assert phrase in about_text, f"about page missing phrase: {phrase}"
        expect(page.locator(".eval-table")).to_be_visible()
        expect(page.locator(".doc-link")).to_have_count(7)
        for link in page.locator(".doc-link").all():
            href = link.get_attribute("href") or ""
            assert href.startswith("https://github.com/fetachino/Protocol-Pilot/"), href
        shot(page, "11-about", full=False)
        shot(page, "11-about-full", full=True)
        steps.append("about page has stack, tools, evaluation, docs, and video")

        # 12. Mobile home + workspace overflow checks
        mobile = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True)
        mpage = mobile.new_page()
        mpage.goto(f"{BASE}/", wait_until="networkidle")
        expect(mpage.locator(".protocol-card").first).to_be_visible()
        assert mpage.locator(".protocol-card").count() >= 4
        expect(mpage.locator(".mobile-bar")).to_be_visible()
        expect(mpage.locator(".sidebar")).to_be_hidden()
        home_overflow = mpage.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert home_overflow <= 1, f"mobile home overflows by {home_overflow}px"
        shot(mpage, "12-mobile-home", full=False)
        mpage.goto(f"{BASE}/protocols/{protocol_id}/", wait_until="networkidle")
        expect(mpage.locator("h1.workspace-title")).to_be_visible()
        workspace_overflow = mpage.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert workspace_overflow <= 1, f"mobile workspace overflows by {workspace_overflow}px"
        mpage.locator("#tab-patients").click()
        mpage.get_by_role("button", name="Screen all patients").click()
        expect(mpage.locator("#workspace-feedback")).to_contain_text("Screening complete", timeout=30000)
        expect(mpage.locator(".patient-card")).to_have_count(12)
        patients_overflow = mpage.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert patients_overflow <= 1, f"mobile patients overflows by {patients_overflow}px"
        shot(mpage, "13-mobile-workspace", full=False)
        mobile.close()
        steps.append("mobile layouts do not overflow horizontally")

        # 13. Offline snapshot fallback
        offline = browser.new_context(viewport={"width": 1280, "height": 900})
        opage = offline.new_page()
        opage.route("**/api/**", lambda route: route.abort())
        opage.route("**/health", lambda route: route.abort())
        opage.route("**/metrics", lambda route: route.abort())
        opage.goto(f"{BASE}/", wait_until="domcontentloaded")
        expect(opage.locator(".snapshot-bar")).to_be_visible(timeout=15000)
        expect(opage.locator(".protocol-card")).to_have_count(4)
        expect(opage.locator(".api-pill")).to_contain_text("Snapshot mode")
        opage.locator(".protocol-card").first.click()
        opage.wait_for_url(re.compile(r"/protocols/\d+/$"))
        expect(opage.locator("h1.workspace-title")).to_be_visible(timeout=15000)
        expect(opage.locator(".snapshot-bar")).to_be_visible()
        shot(opage, "14-snapshot-mode", full=False)
        # Let the API answer again. The app should retry and switch back to live data.
        opage.unroute("**/api/**")
        opage.unroute("**/health")
        opage.unroute("**/metrics")
        expect(opage.locator(".api-pill")).to_contain_text("Live API connected", timeout=15000)
        expect(opage.locator(".snapshot-bar")).to_be_hidden(timeout=15000)
        offline.close()
        steps.append("offline fallback shows snapshot banner, then retries and returns to live data")

        browser.close()

    # Console errors: ignore only the missing demo video head check until the video lands.
    real_console = [m for m in console_errors if "protocolpilot-demo.mp4" not in m and "Failed to load resource" not in m]
    result = {
        "ok": len(page_errors) == 0 and len(real_console) == 0,
        "steps": steps,
        "page_errors": page_errors,
        "console_errors": real_console,
        "ignored_console": [m for m in console_errors if m not in real_console],
    }
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
