"""Record the live app walkthrough for the ProtocolPilot demo video.

This script clicks through the deployed app with Playwright, draws a cursor and
a click pulse ring on every click, and records the browser screen. The scene
starts line up with the narration clips made by demo/narrate.py.

Run with the backend virtual environment (it has Playwright installed):

    python demo/record_demo.py --base https://fetachino.github.io/Protocol-Pilot/ --api https://your-api.example.com
    python demo/record_demo.py --base ... --api ... --dry-run
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

REPO = Path(__file__).resolve().parent.parent
RAW_AUDIO = REPO / "demo" / "raw" / "audio"
RAW_VIDEO = REPO / "demo" / "raw" / "video"
WINDOWS_CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
CHROME = WINDOWS_CHROME if Path(WINDOWS_CHROME).exists() else None

# This script draws a clear clay cursor and a ring pulse at every click.
# It also pauses link navigation long enough for the pulse to be seen.
CURSOR_SCRIPT = r"""
(() => {
  if (window.__ppDemoCursor) return;
  window.__ppDemoCursor = true;

  function mount() {
    if (document.getElementById("pp-cursor")) return;
    const style = document.createElement("style");
    style.textContent = `
      #pp-cursor {
        position: fixed; left: 0; top: 0; width: 22px; height: 22px;
        margin: -11px 0 0 -11px; border-radius: 50%;
        background: #C65A3A; border: 3px solid #FBF7EE;
        box-shadow: 0 0 0 2px #132019, 0 4px 14px rgba(19,32,25,0.35);
        pointer-events: none; z-index: 2147483647;
      }
      .pp-pulse {
        position: fixed; width: 58px; height: 58px; margin: -29px 0 0 -29px;
        border-radius: 50%; border: 4px solid #C65A3A;
        background: rgba(200, 224, 106, 0.28);
        box-shadow: 0 0 0 2px rgba(251, 247, 238, 0.95);
        pointer-events: none; z-index: 2147483646;
        animation: pp-pulse 0.7s ease-out forwards;
      }
      @keyframes pp-pulse {
        0% { transform: scale(0.3); opacity: 1; }
        70% { opacity: 0.95; }
        100% { transform: scale(1.75); opacity: 0; }
      }
    `;
    document.documentElement.appendChild(style);

    const cursor = document.createElement("div");
    cursor.id = "pp-cursor";
    document.documentElement.appendChild(cursor);

    function move(x, y) {
      cursor.style.transform = `translate(${x}px, ${y}px)`;
    }
    move(window.innerWidth / 2, window.innerHeight / 2);

    window.addEventListener("mousemove", (event) => move(event.clientX, event.clientY), true);
    window.addEventListener("mousedown", (event) => {
      move(event.clientX, event.clientY);
      const pulse = document.createElement("div");
      pulse.className = "pp-pulse";
      pulse.style.left = `${event.clientX}px`;
      pulse.style.top = `${event.clientY}px`;
      document.documentElement.appendChild(pulse);
      setTimeout(() => pulse.remove(), 800);
    }, true);

    // Let the click pulse show before a normal link opens another page.
    window.addEventListener("click", (event) => {
      const link = event.target && event.target.closest ? event.target.closest("a[href]") : null;
      if (!link) return;
      const href = link.getAttribute("href") || "";
      if (!href || href.startsWith("#") || link.target === "_blank" || link.hasAttribute("download")) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      const target = link.href;
      setTimeout(() => { window.location.href = target; }, 520);
    }, true);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount);
  } else {
    mount();
  }
})();
"""


def reset_demo(api_base: str) -> None:
    """Clear the live demo database and seed the synthetic data again."""
    url = api_base.rstrip("/") + "/api/demo/reset"
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if curl:
        result = subprocess.run([curl, "-s", "--max-time", "60", "-X", "POST", url], capture_output=True, text=True, check=True)
        body = result.stdout
    else:
        request = urllib.request.Request(url, method="POST", data=b"")
        with urllib.request.urlopen(request, timeout=60) as response:
            body = response.read().decode("utf-8")
    payload = json.loads(body)
    if payload.get("status") != "ok":
        raise RuntimeError(f"Demo reset failed: {payload}")
    print("Demo reset ok")


def smart_click(page: Page, locator, pause_ms: int = 420, dry: bool = False) -> None:
    """Move the mouse to an element, click it, and let the pulse ring show."""
    locator.scroll_into_view_if_needed()
    page.wait_for_timeout(180)
    box = locator.bounding_box()
    if box:
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=10)
        page.wait_for_timeout(220 if not dry else 0)
    locator.click()
    page.wait_for_timeout(120 if dry else pause_ms)


def scroll_to(page: Page, selector: str, dry: bool = False, extra_ms: int = 650) -> None:
    """Smooth-scroll a section into view."""
    page.locator(selector).first.evaluate("(node) => node.scrollIntoView({behavior: 'smooth', block: 'start'})")
    page.wait_for_timeout(60 if dry else extra_ms)


def choose_file(page: Page, button, path: Path, dry: bool = False) -> None:
    """Click a button that opens a file chooser, then choose a local file."""
    button.scroll_into_view_if_needed()
    page.wait_for_timeout(120 if not dry else 0)
    box = button.bounding_box()
    if box:
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=10)
        page.wait_for_timeout(200 if not dry else 0)
    with page.expect_file_chooser() as info:
        button.click()
        page.wait_for_timeout(120 if dry else 380)
    info.value.set_files(str(path))
    page.wait_for_timeout(120 if dry else 500)


def main() -> int:
    parser = argparse.ArgumentParser(description="Record the ProtocolPilot live app walkthrough.")
    parser.add_argument("--base", default="https://fetachino.github.io/Protocol-Pilot/")
    parser.add_argument("--api", required=True)
    parser.add_argument("--dry-run", action="store_true", help="Run the clicks without recording a video.")
    args = parser.parse_args()
    base = args.base.rstrip("/") + "/"
    dry = args.dry_run

    durations_path = RAW_AUDIO / "durations.json"
    if not durations_path.exists():
        print("Run python demo/narrate.py first so the narration clips and durations exist.")
        return 1
    narration = json.loads(durations_path.read_text(encoding="utf-8"))
    durations = {row["key"]: row["duration"] for row in narration["segments"]}

    reset_demo(args.api)
    RAW_VIDEO.mkdir(parents=True, exist_ok=True)
    for old in RAW_VIDEO.glob("*.webm"):
        old.unlink()

    base_file = REPO / "backend" / "data" / "protocols" / "HT-301_v1.0.pdf"
    amendment_file = REPO / "backend" / "data" / "protocols" / "HT-301_v2.0_amendment.pdf"

    timeline: list[dict] = []
    steps: list[str] = []

    with sync_playwright() as playwright:
        launch_args = {"headless": True, "args": ["--force-color-profile=srgb", "--disable-features=Translate"]}
        if CHROME:
            launch_args["executable_path"] = CHROME
        browser = playwright.chromium.launch(**launch_args)
        context_args = {"viewport": {"width": 1440, "height": 900}, "locale": "en-US"}
        if not dry:
            context_args["record_video_dir"] = str(RAW_VIDEO)
            context_args["record_video_size"] = {"width": 1440, "height": 900}
        context = browser.new_context(**context_args)
        context.add_init_script(CURSOR_SCRIPT)
        page = context.new_page()
        page.set_default_timeout(45000)

        created = time.monotonic()
        page.goto(base, wait_until="networkidle")
        expect(page.locator(".protocol-card")).to_have_count(4)
        expect(page.locator(".api-pill")).to_contain_text("Live API connected")
        expect(page.locator("#demo-user-select")).to_have_value("coordinator")
        home_ready = time.monotonic()
        lead_in = home_ready - created
        page.wait_for_timeout(120 if dry else 450)
        print(f"Home ready in {lead_in:.2f}s")

        def run_scene(key: str, action) -> None:
            start = time.monotonic() - home_ready
            pads = 0 if dry else 320
            action()
            elapsed = time.monotonic() - home_ready - start
            target = 0 if dry else durations.get(key, 0) + pads / 1000
            if elapsed < target:
                page.wait_for_timeout(int((target - elapsed) * 1000))
            else:
                page.wait_for_timeout(60 if dry else 220)
            end = time.monotonic() - home_ready
            timeline.append({"key": key, "start": round(start, 3), "end": round(end, 3), "audio": durations.get(key, 0)})
            steps.append(key)
            print(f"Scene {key:<10} start={start:6.2f}s end={end:6.2f}s audio={durations.get(key, 0):.2f}s")

        # 1. Problem: the home page with the brand and how it works card.
        def scene_problem():
            page.mouse.move(540, 360, steps=14)
            page.wait_for_timeout(60 if dry else 2600)
            page.mouse.move(1120, 520, steps=18)
            page.wait_for_timeout(60 if dry else 1800)
            page.mouse.move(820, 640, steps=10)

        run_scene("problem", scene_problem)

        # 2. Upload a synthetic HT-301 base protocol and extract it.
        def scene_upload():
            scroll_to(page, "#upload", dry)
            choose_file(page, page.locator(".dropzone"), base_file, dry)
            smart_click(page, page.get_by_role("button", name=re.compile("Upload and extract")), dry=dry)
            page.wait_for_url(re.compile(r"/protocols/\d+/$"), timeout=60000)
            page.wait_for_load_state("networkidle")
            expect(page.locator("h1.workspace-title")).to_contain_text("GLX-301")
            expect(page.locator(".workspace-meta")).to_contain_text("v1.0 Original")
            page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
            page.wait_for_timeout(60 if dry else 700)
            page.mouse.move(1000, 430, steps=12)
            page.mouse.move(640, 600, steps=12)

        run_scene("upload", scene_upload)

        # 3. Agent huddle: structured messages with a disagreement, fix, and flag.
        def scene_agents():
            smart_click(page, page.locator("#tab-agents"))
            expect(page.locator(".agent-message")).to_have_count(9)
            scroll_to(page, ".agent-message-disagreement", dry)
            page.mouse.move(900, 520, steps=12)
            page.wait_for_timeout(60 if dry else 900)

        run_scene("agents", scene_agents)

        # 4. Checklist: tick one task and see the saved note.
        def scene_checklist():
            smart_click(page, page.locator("#tab-checklist"))
            expect(page.locator(".check-item").first).to_be_visible()
            scroll_to(page, ".check-item", dry)
            smart_click(page, page.locator(".check-item .check-toggle").first)
            expect(page.locator("#workspace-feedback")).to_contain_text("Marked", timeout=30000)
            page.mouse.move(760, 520, steps=8)

        run_scene("checklist", scene_checklist)

        # 5. Patient screening: screen all synthetic patients, expand SYN-001.
        def scene_patients():
            smart_click(page, page.locator("#tab-patients"))
            smart_click(page, page.get_by_role("button", name="Screen all patients"))
            expect(page.locator("#workspace-feedback")).to_contain_text("Screening complete", timeout=60000)
            expect(page.locator(".patient-card")).to_have_count(12)
            first = page.locator(".patient-card").first
            expect(first).to_contain_text("SYN-001")
            expect(first).to_contain_text("Needs human review")
            scroll_to(page, ".patient-card", dry)
            smart_click(page, first.locator("summary"))
            expect(first.locator(".check-row")).to_have_count(14)
            page.mouse.move(1000, 650, steps=10)

        run_scene("patients", scene_patients)

        # 6. Amendment: upload the revised PDF and show eight changes.
        def scene_amendment():
            smart_click(page, page.locator("#tab-amendments"))
            choose_file(page, page.get_by_role("button", name="Choose PDF"), amendment_file, dry)
            smart_click(page, page.get_by_role("button", name=re.compile("Compare amendment")))
            expect(page.locator("#workspace-feedback")).to_contain_text("Amendment compared", timeout=60000)
            expect(page.locator(".change-card")).to_have_count(8)
            scroll_to(page, ".change-card", dry)
            page.mouse.move(1040, 560, steps=12)
            page.wait_for_timeout(60 if dry else 1200)

        run_scene("amendment", scene_amendment)

        # 7. Audit trail: show rows and export the JSON file.
        def scene_audit():
            smart_click(page, page.locator("#tab-audit"))
            expect(page.locator(".audit-row").first).to_be_visible()
            scroll_to(page, ".audit-row", dry)
            with page.expect_download() as download_info:
                smart_click(page, page.get_by_role("button", name=re.compile("Export audit JSON")))
            download_info.value.save_as(str(RAW_VIDEO / "audit-export-demo.json"))
            page.mouse.move(900, 600, steps=10)

        run_scene("audit", scene_audit)

        # 8. Field guide: evaluation metrics and the closing line.
        def scene_metrics():
            field_guide = page.locator(".sidebar a", has_text="Field guide").first
            smart_click(page, field_guide, pause_ms=600)
            page.wait_for_url(re.compile(r"/about/$"), timeout=30000)
            page.wait_for_load_state("networkidle")
            expect(page.locator(".eval-table")).to_be_visible(timeout=30000)
            scroll_to(page, ".eval-table", dry, extra_ms=900)
            page.mouse.move(760, 430, steps=14)
            page.wait_for_timeout(60 if dry else 900)
            page.mouse.move(920, 610, steps=12)

        run_scene("metrics", scene_metrics)

        tail = 0.25 if dry else 1.1
        page.wait_for_timeout(int(tail * 1000))
        total = time.monotonic() - home_ready
        timeline_path = RAW_VIDEO / "timeline.json"
        timeline_path.write_text(
            json.dumps(
                {
                    "base": base,
                    "lead_in": round(lead_in, 3),
                    "total": round(total, 3),
                    "scenes": timeline,
                    "steps": steps,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        video_path = None
        if not dry:
            video_path = page.video.path()
        page.close()
        if not dry and video_path:
            saved = RAW_VIDEO / "walkthrough.webm"
            if Path(video_path).resolve() != saved.resolve():
                shutil.copyfile(video_path, saved)
            print(f"Saved raw video: {saved}")
        context.close()
        browser.close()

    print(f"Done in {total:.1f}s. Scenes: {len(steps)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
