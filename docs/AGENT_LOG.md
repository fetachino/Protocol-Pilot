# ProtocolPilot agent log

ProtocolPilot uses six agents that work together through structured messages.
Every message has a sender, a receiver, a kind, a subject, a body, optional
citations, and a confidence score. The same messages appear in the app on the
Agents page and on each protocol's Agents tab.

This file is generated from real seeded demo runs in a throwaway database and
from the real GitHub pull request, review, and issue history. To rebuild it:
`cd backend` then `python scripts/export_agent_log.py`.

Generated: 2026-12-25 15:30 UTC

> All data here is synthetic. No real patient data is used.

## 1. Message format

| Field | Meaning |
| --- | --- |
| `from_agent`, `to_agent` | Who sent the message and who should read it |
| `kind` | `proposal`, `decision`, `handoff`, `review`, `disagreement`, `fix`, `flag`, or `approval` |
| `subject`, `body` | Short title and the plain-English message |
| `structured` | Machine-readable facts such as counts, checks, or decisions |
| `citations` | Page number, quote, and section for evidence |
| `confidence` | Score from 0 to 1. Low scores are flagged for a human reviewer |

Need help reading a kind? A **disagreement** means QA found a problem.
A **fix** means the backend applied a correction. A **flag** means a person
must review the item before it can be approved.

## 2. The six agents

| Agent | Branch | Mission |
| --- | --- | --- |
| Product Manager Agent (`product_manager`) | `agent/product-manager` | Reads Jira-style tickets and writes user stories, acceptance criteria, and priorities. |
| Architect Agent (`architect`) | `agent/architect` | Designs the API, database, agent workflow, and system diagram. |
| Backend Developer Agent (`backend_developer`) | `agent/backend` | Builds document ingestion, RAG, extraction, and APIs. |
| Frontend Developer Agent (`frontend_developer`) | `agent/frontend` | Builds a clean, accessible dashboard. |
| QA Tester Agent (`qa_tester`) | `agent/qa` | Writes and runs tests, checks extraction accuracy, and blocks bad merges. |
| Compliance and Audit Agent (`compliance_auditor`) | `agent/compliance` | Checks every answer has a citation, logs decisions, and flags low confidence items for human review. |

## 3. Real pull request and review history

Each agent worked on its own branch. QA reviewed every pull request and CI
had to pass before merge.

| PR | Agent branch | Title | Opened | Merged | Link |
| --- | --- | --- | --- | --- | --- |
| #11 | `agent/product-manager` | docs(pm): add ProtocolPilot PRD and ticket breakdown | 2026-12-23 23:24 UTC | 2026-12-23 23:25 UTC | [PR #11](https://github.com/fetachino/Protocol-Pilot/pull/11) |
| #12 | `agent/architect` | docs(architect): add architecture and API contract | 2026-12-23 23:28 UTC | 2026-12-23 23:29 UTC | [PR #12](https://github.com/fetachino/Protocol-Pilot/pull/12) |
| #13 | `agent/backend` | feat(backend): add FastAPI ingestion, RAG, screening, amendments, and six-agent workflow | 2026-12-24 00:02 UTC | 2026-12-24 00:04 UTC | [PR #13](https://github.com/fetachino/Protocol-Pilot/pull/13) |
| #14 | `agent/frontend` | feat(frontend): add ProtocolPilot dashboard, custom brand, protocol workspace, and field guide | 2026-12-24 00:39 UTC | 2026-12-24 00:42 UTC | [PR #14](https://github.com/fetachino/Protocol-Pilot/pull/14) |
| #15 | `agent/qa` | test(qa): add evaluation harness, Postgres pgvector CI, browser smoke test, and QA report | 2026-12-24 00:51 UTC | 2026-12-24 00:53 UTC | [PR #15](https://github.com/fetachino/Protocol-Pilot/pull/15) |
| #16 | `agent/compliance` | docs(compliance): generate agent log, fix architecture queue wording, and add audit notes | 2026-12-24 01:01 UTC | 2026-12-24 01:05 UTC | [PR #16](https://github.com/fetachino/Protocol-Pilot/pull/16) |
| #17 | `agent/infra` | chore(infra): add Docker, Kubernetes, AWS, Databricks, Render setups and architecture diagram | 2026-12-24 01:14 UTC | 2026-12-24 01:23 UTC | [PR #17](https://github.com/fetachino/Protocol-Pilot/pull/17) |
| #18 | `agent/architect` | docs(demo): add narrated walkthrough video, scripts, and refreshed evaluation | 2026-12-24 02:04 UTC | 2026-12-24 02:07 UTC | [PR #18](https://github.com/fetachino/Protocol-Pilot/pull/18) |
| #19 | `agent/architect` | docs: add full README, live screenshots, and refreshed agent log | 2026-12-24 02:21 UTC | 2026-12-24 02:24 UTC | [PR #19](https://github.com/fetachino/Protocol-Pilot/pull/19) |
| #20 | `agent/architect` | docs: trim README to product documentation | 2026-12-24 02:59 UTC | 2026-12-24 03:08 UTC | [PR #20](https://github.com/fetachino/Protocol-Pilot/pull/20) |
| #21 | `agent/backend` | feat: OCR, demo roles, MCP server, Render blueprint, and README updates | 2026-12-24 18:39 UTC | 2026-12-24 18:44 UTC | [PR #21](https://github.com/fetachino/Protocol-Pilot/pull/21) |
| #22 | `agent/architect` | docs: refresh live backend link and agent log | 2026-12-24 18:52 UTC | 2026-12-24 18:55 UTC | [PR #22](https://github.com/fetachino/Protocol-Pilot/pull/22) |
| #24 | `agent/infra` | fix(deploy): deploy Render API with Neon Postgres and update live links | 2026-12-25 03:04 UTC | 2026-12-25 03:07 UTC | [PR #24](https://github.com/fetachino/Protocol-Pilot/pull/24) |
| #25 | `agent/architect` | docs: regenerate agent log with Render and Neon deployment history | 2026-12-25 03:16 UTC | 2026-12-25 03:18 UTC | [PR #25](https://github.com/fetachino/Protocol-Pilot/pull/25) |
| #26 | `agent/frontend` | fix(frontend): wait for a sleeping free API and show a waking notice | 2026-12-25 03:25 UTC | 2026-12-25 03:28 UTC | [PR #26](https://github.com/fetachino/Protocol-Pilot/pull/26) |
| #27 | `agent/architect` | docs: regenerate agent log with cold start fix history | 2026-12-25 03:29 UTC | 2026-12-25 03:32 UTC | [PR #27](https://github.com/fetachino/Protocol-Pilot/pull/27) |
| #29 | `agent/frontend` | fix(frontend): recover from snapshot mode when the live API wakes | 2026-12-25 15:27 UTC | 2026-12-25 15:30 UTC | [PR #29](https://github.com/fetachino/Protocol-Pilot/pull/29) |

### QA review comments

**PR #11 · fetachino · 2026-12-23T23:25:05Z**

QA Tester Agent review: PASS with notes.

- All ten tickets (PROTO-101 to PROTO-110) have a story, priority, and acceptance criteria.
- P0 stories map to the trusted extraction, screening, change control, and audit slices.
- Note for later PRs: tests must prove each acceptance criterion, especially the rule that low confidence items never auto-approve.
- No blocking issues found in this docs-only change.

**PR #12 · fetachino · 2026-12-23T23:28:45Z**

QA Tester Agent review: PASS with one build note.

- The API contract covers every PRD story and names the exact response fields.
- The citation gate and human review rule are clear.
- Build note for Backend: the frontend will rely on counts, reviews, amendment stats, and evaluation fields without null surprises. Backend tests must lock these shapes.
- No blocking issues.

**PR #13 · fetachino · 2026-12-24T00:03:09Z**

## QA review - PASS with one follow-up

I read the diff against docs/API.md and ran the backend suite.

### What I checked
- Upload rejects empty files, wrong extensions, fake PDFs, broken PDFs, blank pages, and PDFs with no protocol sections. Size limit returns 413.
- Every extracted rule stores a page and quote, and the citation check runs before compliance approval.
- Screening returns a check for each eligibility rule. A failed rule wins over an uncertain rule. Rules with no machine check (I8) go to human review.
- Resolving a screening review updates the screening and writes an audit event. Resolving a rule review clears the flag and re-screens.
- The agent graph sends 6 messages for a clean protocol and 9 messages (disagreement, fix, re-check, approval, flag) when a low-confidence rule exists. Invalid citations block compliance.
- A bad amendment leaves the active version unchanged. A good amendment switches the active version and the diff is 8 changes for HT-301.
- Audit, export, Prometheus metrics, JSON logs, and the worker fallback work.

### Follow-up (not a code blocker)
- docs/ARCHITECTURE.md shows the Redis worker as the owner of ingestion, but the code runs ingestion inside the upload request and uses Redis as an audit/event queue. Please correct the doc in the compliance/docs branch so the diagram matches the code.
- The 2 pgvector tests need a real PostgreSQL service, so they are skipped on SQLite. The QA branch adds a Postgres CI job so they run there.

Verdict: safe to merge. The API contract and tests line up.

**PR #14 · fetachino · 2026-12-24T00:40:35Z**

## QA review - one small fix, then merge

I ran the browser smoke flow against the live API and the static build. All main flows work: upload, screening, review resolve, checklist tick, amendment diff, agent transcript, audit export, ask + refusal, agents page, about page, mobile layout, and snapshot fallback.

### Checks
- Lint, Vitest (17 tests), and static build pass.
- No horizontal overflow at 390 px on home, workspace, and patients.
- Every write shows a clear error when the API is offline. Reads fall back to the snapshot with a visible banner.
- Favicon and logo load with 200.
- The About page includes the full stack list, tools used, evaluation table, and docs links.

### Fix request before merge
- In Workspace.tsx the header button label is hard-coded as Screen 12 patients. Use protocol.counts.patients_total so the label stays correct if the synthetic roster changes. Also use it in the patients toolbar copy.

Everything else looks good. I will re-check after the fix commit.

**PR #14 · fetachino · 2026-12-24T00:42:38Z**

## QA re-check - PASS

The header button and patients copy now use the loaded patient count. Lint, Vitest (17 tests), build, and all CI checks pass on commit e98243f. Safe to merge.

**PR #15 · fetachino · 2026-12-24T00:53:30Z**

## QA review - PASS

All six CI jobs passed on commit 3fa9eeb:
- Repo hygiene
- Backend tests and coverage (42 passed, 2 skipped on SQLite, 92.4% coverage)
- Postgres + pgvector tests (full suite on pgvector/pgvector:pg16, no skips)
- Frontend tests and build (17 passed, 66 static pages)
- Evaluation accuracy gate (all four accuracy gates pass)
- Browser smoke test (13 Playwright flows passed against a live API and static frontend)

The evaluation report now shows 59 of 59 combined tests and backend coverage. The About page reads the same fields. Ready to merge.

**PR #16 · fetachino · 2026-12-24T01:03:31Z**

## QA review - one doc fix, then merge

### What I checked
- I read the architecture diagram and wording against backend/app/routes and backend/app/queue.py. Uploads run inline in the API request, and Redis carries audit and request events to the event worker. The QA follow-up from PR #13 is now correct.
- I re-ran backend/scripts/export_agent_log.py. It writes the file from real seeded runs in a throwaway database and real GitHub PR, review, and issue history. Citation checks pass: 116 of 116 active rules and 15 of 15 message citation sets are valid.
- No env files or secrets were added. Repo hygiene passes.
- Backend tests, Postgres pgvector tests, frontend build, and evaluation gate all pass.

### Fix request before merge
- docs/COMPLIANCE.md says the low confidence threshold default is 0.8. backend/app/config.py uses 0.75. Please correct the doc to 0.75 so the audit note matches the code.

Everything else looks good. I will re-check after the fix.

**PR #16 · fetachino · 2026-12-24T01:05:48Z**

## QA re-check - PASS

docs/COMPLIANCE.md now matches backend/app/config.py at 0.75. All six CI jobs pass on commit 93082f9. Safe to merge.

**PR #17 · fetachino · 2026-12-24T01:17:55Z**

## QA review - one small Render spec fix, then merge

### What I checked
- Backend tests: 46 passed, 2 skipped on SQLite. New tests cover the CSV analytics exporter, infra JSON files, and the Lambda handler.
- I exported CSV files locally. The manifest and all six CSV files are written, and every exported rule keeps its citation quote.
- I parsed docker-compose.yml, render.yaml, and infra/k8s/protocolpilot.yaml with a YAML parser. All eight Kubernetes documents load.
- AWS JSON files parse, and the S3 bucket policy now matches the AES256 upload header the storage adapter sends.
- The architecture SVG renders cleanly at 1280 px and uses the same colors and type feel as the app.
- All six CI jobs pass, including Postgres pgvector and the browser smoke test.

### Fix request before merge
- In render.yaml, Render now calls the Key Value service type `keyvalue` and lists `redis` as a deprecated alias. Change the Redis service to `type: keyvalue` and update the fromService reference to match.

Also a note for the final docs branch: docs/QA_REPORT.md still says 42 backend tests and 59 combined. Refresh those numbers after this merge (should be 46 backend and 63 combined).

**PR #17 · fetachino · 2026-12-24T01:22:57Z**

## QA re-check - PASS

render.yaml now uses type: keyvalue for Redis and the fromService references match. All six CI jobs pass on commit a1ed006. Safe to merge.

**PR #18 · fetachino · 2026-12-24T02:07:42Z**

## QA review - PASS

I reviewed the demo assets, scripts, and refreshed evaluation numbers.

### What I checked
- **Evaluation refresh:** `docs/EVALUATION.md`, `docs/eval_results.json`, and `backend/data/eval/latest.json` match the new run: 63 of 63 tests passed (46 backend + 17 frontend), coverage 92.5%, all accuracy gates 100%, median latency 143.1 ms, cost $0.0000.
- **Frontend snapshot:** regenerated with the new test counts and still loads four protocols.
- **Demo scripts:** `demo/record_demo.py` adds a visible warm clay cursor and ring pulse on every click, waits for each pulse to show, and records real clicks on the live GitHub Pages site. No secrets or env files. Comments and text use simple English.
- **Narration:** `demo/narrate.py` uses the upbeat `en-US-EmmaNeural` voice at +10% rate and +3Hz pitch. The script is simple English and matches the eight scenes.
- **Video:** `frontend/public/demo/protocolpilot-demo.mp4` is 93.3 seconds (under 2 minutes), 1440x900 H.264 with AAC stereo audio, 7.72 MB. I checked frames from all eight scenes and saw the cursor and click ring on clicks. Audio is present and normalized.
- **Repo hygiene:** no `.env` or `.env.example` files, no keys, only synthetic data. All CI checks pass on PR #18.

Safe to merge.

**PR #19 · fetachino · 2026-12-24T02:24:05Z**

## QA review - PASS

I reviewed the README, screenshots, and regenerated agent log.

### What I checked
- **README links:** live app, video file, API health, API docs, and all relative repo links resolve. The README video link returns the 1440 x 900 MP4 (93.3 seconds) and the video plays on the Field guide page.
- **README coverage:** top links include live app and narrated video, plus screenshots, architecture diagram, local run steps, exact stack, tools used, agent roles, GitHub process, evaluation results, configuration names only, deployment notes, limitations, and docs map. Text uses simple English.
- **Screenshots:** 9 screenshots come from the live GitHub Pages site with the live API connected. No real data.
- **Agent log:** regenerated with PRs #16, #17, and #18 and their QA comments. Citation checks stay 116 of 116 active rules and 15 of 15 message citation sets.
- **Repo hygiene and tests:** no `.env` or `.env.example` files, no secrets. All six CI checks pass on PR #19, including Postgres pgvector, evaluation gate, and browser smoke test.
- **Live checks:** home shows 4 protocols and LIVE API CONNECTED, video readyState 4 with zero console errors.

Safe to merge.

**PR #20 · fetachino · 2026-12-24T03:08:17Z**

## QA review - PASS

I reviewed the README changes.

### What I checked
- **Scope:** README now documents the product only. Removed the Brand and design section, demo production details, and first-person wording. Kept live links, features, screenshots, architecture, agent roles, repository workflow, stack, evaluation, local setup, configuration, deployment, limitations, and docs.
- **Tech stack badges:** The stack is shown as shield badge rows like the reference image. All 45 badge URLs return 200. Covers Python and SQL, Java/Scala/R plus skills, FastAPI, React, TypeScript, Next.js, LangGraph, LangChain, pgvector, AWS services, Databricks and Unity Catalog, PostgreSQL, Docker, Kubernetes, GitHub Actions, GitHub Pages, LLM APIs, and tools used.
- **Links:** All relative README links resolve.
- **Checks:** All six CI checks pass on PR #20. No code, env files, or secrets changed.

Safe to merge.

**PR #21 · fetachino · 2026-12-24T18:44:05Z**

## QA review - approved

### What I checked
- All six CI jobs pass on the latest commit: Repo hygiene, Backend tests and coverage, Postgres + pgvector tests, Frontend tests and build, Evaluation accuracy gate, and Browser smoke test.
- Backend suite: 61 passed, 2 skipped on SQLite; 94.3% coverage. Vitest: 17 passed. Static build: 66 pages.
- Browser smoke: all 13 steps passed locally with 0 page errors and 0 console errors, including the Coordinator to Reviewer role switch and the offline snapshot fallback.
- MCP demo runs end to end over stdio: server lists 5 tools, returns protocols, cited rules, a cited answer, and the evaluation summary.
- Render blueprint now uses only free-compatible services (API, PostgreSQL 16, Key Value); PostgreSQL URLs normalize to psycopg 3; Docker CMD honors `PORT`.
- README has the problem and solution sections and the metrics near the top: 100.0% eligibility/citations/visits/amendment F1, 78/78 tests, 120.4 ms median latency, $0.0000 per document.
- Brand check confirms the current files use ProtocolPilot only.
- No env files or secrets are committed.

Safe to merge.

**PR #22 · fetachino · 2026-12-24T18:55:03Z**

## QA review - approved

Docs-only update. All six CI checks pass. README now points to the live tunnel backend and the regenerated agent log includes PR #21. The Render blueprint remains ready for the permanent backend deployment once a Render API key is available.

Safe to merge.

**PR #24 · fetachino · 2026-12-25T03:15:23Z**

QA review: approved for merge.

Checked the diff for render.yaml, backend/tests/test_infra_assets.py, README.md, infra/README.md, docs/ARCHITECTURE.md, and docs/QA_REPORT.md.

- render.yaml now creates only the free API web service and free Key Value instance. It has no Render Postgres database block.
- DATABASE_URL is sync: false with no value or fromDatabase reference. The connection string stays in the Render dashboard, and no .env or secret is in the repo or the diff.
- The infra test checks that databases is absent and that DATABASE_URL has no hardcoded value. The full backend suite and the Postgres + pgvector job both pass.
- Live checks: GET https://protocolpilot-api.onrender.com/health returns 200 with database=postgresql, vector_store=pgvector, and queue=redis. The Pages app shows LIVE API CONNECTED, loads the four seeded protocols, and has 0 console errors.
- Docs use simple English and match the new Render + Neon setup. No unrelated changes.

All six CI jobs pass: repo hygiene, backend tests, Postgres + pgvector tests, frontend build/tests, evaluation gate, and browser smoke test.

Follow-up after merge: run a manual Render Blueprint sync to remove the old protocolpilot-db resource, confirm the API service still keeps the Neon DATABASE_URL, recheck /health, then regenerate docs/AGENT_LOG.md with PR #24 and issue #23 in the history.

**PR #25 · fetachino · 2026-12-25T03:16:11Z**

QA review: approved for merge.

Docs-only update to docs/AGENT_LOG.md.

- Regenerated from the real seeded demo runs and the GitHub CLI history.
- Adds merged PR #22 and PR #24 and the clean QA review for the Render + Neon deployment.
- Diff is 28 inserted lines and 1 timestamp change. No app code, workflow, or secret changes.
- No control characters or secret values in the file.

Safe to merge after CI passes.

**PR #26 · fetachino · 2026-12-25T03:28:56Z**

QA review: approved for merge.

Checked the diff for frontend/src/lib/api.ts, frontend/src/components/Shell.tsx, frontend/src/lib/api.test.ts, README.md, docs/QA_REPORT.md, docs/EVALUATION.md, docs/eval_results.json, and backend/data/eval/latest.json.

- Read timeout is 75 seconds so the first request can wait for a sleeping Render free instance instead of dropping into snapshot mode after 15 seconds.
- Write timeouts cover wake-up time plus the work: upload and reset 120 seconds, screening and huddle 90 seconds.
- The shell shows a Waking API pill and a notice after 3 seconds only while the first health check is pending and the source is not live. Snapshot mode still wins when the API really is offline.
- New Vitest test proves the request is not aborted at 16 seconds and resolves after a 55 second wake-up.
- Evaluation files are regenerated from a real local run: 79 of 79 tests, 94.3% coverage, all accuracy gates 100%.
- Live write path checked from the Pages origin to the Render API: demo login 200 and screening 200 with 12 results. The live demo was reset to the seeded state afterward (4 protocols, 2 open reviews).

All six CI jobs pass. Safe to merge.

**PR #27 · fetachino · 2026-12-25T03:30:08Z**

QA review: approved for merge.

Docs-only update to docs/AGENT_LOG.md.

- Regenerated from the real seeded demo runs and the GitHub CLI history.
- Adds merged PR #25 and PR #26 and their QA review comments.
- Diff is 31 inserted lines and 1 timestamp change. No app code, workflow, or secret changes.
- No control characters or secret values in the file.

Safe to merge after CI passes.

**PR #29 · fetachino · 2026-12-25T15:29:58Z**

## QA Tester Agent review

Checked the diff and the running app. The fix covers the real failure path:

- A sleeping Render API can fail a request or return a 502/503/504 gateway error. Reads now fall back to the snapshot and the shell retries health with backoff instead of staying in snapshot mode forever.
- The retry loop checks again on `online` and `visibilitychange`, and the snapshot banner has a "Try now" button.
- When the API answers, the source switches back to `live`, the demo session starts again, and dashboard, workspace, agents, and about pages refresh their data without a page reload.
- The About page no longer mentions a temporary tunnel.

Verification:

- All 6 CI checks pass: repo hygiene, backend tests, Postgres + pgvector tests, frontend tests and build, evaluation gate, and browser smoke.
- Frontend tests: 22 passed.
- Browser smoke test: all 13 steps passed, including the new offline snapshot to live recovery check.
- Local browser check against the built static site confirmed recovery from snapshot mode to "LIVE API CONNECTED" after the API became available.

QA approves this merge.

## 4. Tickets (GitHub Issues used like Jira)

| Issue | Title | Labels | State | Link |
| --- | --- | --- | --- | --- |
| #1 | [PROTO-101] Upload protocol PDF and extract cited rules | priority:P0, agent:backend | CLOSED | [#1](https://github.com/fetachino/Protocol-Pilot/issues/1) |
| #2 | [PROTO-102] Build rule data model and RAG index | priority:P0, agent:architect | CLOSED | [#2](https://github.com/fetachino/Protocol-Pilot/issues/2) |
| #3 | [PROTO-103] Generate a site checklist from extracted rules | priority:P0, agent:backend | CLOSED | [#3](https://github.com/fetachino/Protocol-Pilot/issues/3) |
| #4 | [PROTO-104] Screen synthetic patients and flag uncertain cases | priority:P0, agent:compliance | CLOSED | [#4](https://github.com/fetachino/Protocol-Pilot/issues/4) |
| #5 | [PROTO-105] Upload an amendment and detect changed rules | priority:P0, agent:backend | CLOSED | [#5](https://github.com/fetachino/Protocol-Pilot/issues/5) |
| #6 | [PROTO-106] Show six agents talking with structured messages | priority:P1, agent:product-manager | CLOSED | [#6](https://github.com/fetachino/Protocol-Pilot/issues/6) |
| #7 | [PROTO-107] Add audit trail and observability metrics | priority:P0, agent:compliance | CLOSED | [#7](https://github.com/fetachino/Protocol-Pilot/issues/7) |
| #8 | [PROTO-108] Build a distinct, accessible dashboard and brand | priority:P1, agent:frontend | CLOSED | [#8](https://github.com/fetachino/Protocol-Pilot/issues/8) |
| #9 | [PROTO-109] Create labeled evaluation data and report accuracy | priority:P0, agent:qa | CLOSED | [#9](https://github.com/fetachino/Protocol-Pilot/issues/9) |
| #10 | [PROTO-110] Deploy publicly and publish the narrated demo | priority:P1, agent:architect | CLOSED | [#10](https://github.com/fetachino/Protocol-Pilot/issues/10) |
| #23 | [PROTO-111] Deploy permanent Render backend with Neon Postgres | priority:P1, agent:backend | CLOSED | [#23](https://github.com/fetachino/Protocol-Pilot/issues/23) |
| #28 | [PROTO-112] Keep the live site connected when the free API wakes up | priority:P1, agent:frontend | CLOSED | [#28](https://github.com/fetachino/Protocol-Pilot/issues/28) |

## 5. Agent messages from the seeded synthetic demo

Each seeded protocol was ingested by the backend. The agent graph ran on the
active version and stored every message below.

| Run | Protocol | Version | Messages | Kinds | Summary |
| --- | --- | --- | --- | --- | --- |
| 1 | HT-301 | 1.0 Original | 9 | approval: 2, decision: 1, disagreement: 1, fix: 1, flag: 1, handoff: 2, proposal: 1 | QA raised a human review gate, Backend applied the fix, and Compliance approved with conditions. |
| 2 | HT-301 | 2.0 Amendment 1 | 9 | approval: 2, decision: 1, disagreement: 1, fix: 1, flag: 1, handoff: 2, proposal: 1 | QA raised a human review gate, Backend applied the fix, and Compliance approved with conditions. |
| 3 | HT-402 | 1.0 Original | 6 | approval: 1, decision: 1, handoff: 2, proposal: 1, review: 1 | All six agents approved: every rule has a valid citation and no low confidence items were found. |
| 4 | HT-402 | 2.0 Amendment 1 | 6 | approval: 1, decision: 1, handoff: 2, proposal: 1, review: 1 | All six agents approved: every rule has a valid citation and no low confidence items were found. |
| 5 | HT-501 | 1.0 Original | 6 | approval: 1, decision: 1, handoff: 2, proposal: 1, review: 1 | All six agents approved: every rule has a valid citation and no low confidence items were found. |
| 6 | HT-501 | 2.0 Amendment 1 | 6 | approval: 1, decision: 1, handoff: 2, proposal: 1, review: 1 | All six agents approved: every rule has a valid citation and no low confidence items were found. |
| 7 | HT-601 | 1.0 Original | 6 | approval: 1, decision: 1, handoff: 2, proposal: 1, review: 1 | All six agents approved: every rule has a valid citation and no low confidence items were found. |
| 8 | HT-601 | 2.0 Amendment 1 | 6 | approval: 1, decision: 1, handoff: 2, proposal: 1, review: 1 | All six agents approved: every rule has a valid citation and no low confidence items were found. |

Total: **8 runs** and **54 messages**. Kinds: approval: 10, decision: 8, disagreement: 2, fix: 2, flag: 2, handoff: 16, proposal: 8, review: 6.

### Featured run: disagreement, fix, and human review flag

Protocol **HT-301** version **2.0 Amendment 1** · run #2 · 9 messages · QA raised a human review gate, Backend applied the fix, and Compliance approved with conditions.

**#1 · Product Manager Agent → Architect Agent** (`product_manager` → `architect`)  
Kind: **proposal** (Proposal) · confidence: **0.93** · subject: **Stories ready for HT-301 2.0 Amendment 1**

I read 10 Jira-style tickets (PROTO-101 to PROTO-110) and set 7 as P0 for this huddle. For HT-301 2.0 Amendment 1, the priority is trusted extraction with page citations, a clear site checklist, and a human review gate for anything uncertain.

Structured data: `{"tickets_read": ["PROTO-101", "PROTO-102", "PROTO-103", "PROTO-104", "PROTO-105", "PROTO-106", "PROTO-107", "PROTO-108", "PROTO-109", "PROTO-110"], "p0": ["PROTO-101", "PROTO-102", "PROTO-103", "PROTO-104", "PROTO-105", "PROTO-107", "PROTO-109"], "p1": ["PROTO-106", "PROTO-108", "PROTO-110"], "stories": [{"id": "PROTO-101", "title": "Upload protocol PDF and extract cited rules", "priority": "P0", "owner": "backend_developer"}, {"id": "PROTO-102", "title": "Build rule data model and RAG index", "priority": "P0", "owner": "architect"}, {"id": "PROTO-103", "title": "Generate a site checklist from extracted rules", "priority": "P0", "owner": "backend_developer"}, {"id": "PROTO-104", "title": "…`

**#2 · Architect Agent → Backend Developer Agent** (`architect` → `backend_developer`)  
Kind: **decision** (Decision) · confidence: **0.94** · subject: **Versioned design is ready**

I mapped the P0 stories to our versioned design. Rules, checklist items, and RAG chunks are stored per protocol version, so every amendment compares cleanly with the last active version. The API returns citations with every rule, screening check, and answer.

Structured data: `{"api": ["POST /api/protocols/upload", "POST /api/protocols/{id}/screen", "POST /api/protocols/{id}/amendments", "POST /api/protocols/{id}/agents/run", "GET /api/protocols/{id}/audit"], "tables": ["protocol_versions", "rules", "chunks", "checklist_items", "screenings", "reviews", "amendments", "changes", "audit_events"], "workflow": "langgraph_six_agent_huddle", "version_scope": "version_id on rules, chunks, checklist, screenings, and amendments"}`

**#3 · Backend Developer Agent → Frontend Developer Agent** (`backend_developer` → `frontend_developer`)  
Kind: **handoff** (Handoff) · confidence: **0.96** · subject: **Extraction and RAG index are ready**

Extraction for HT-301 2.0 Amendment 1 is ready: 15 eligibility rules, 6 visits, 3 endpoints, 5 safety rules, and 3 data rules. Every rule stores a page and a quote from that page. The RAG index has 20 chunks. The amendment diff found 8 changes: 2 added, 0 removed, 6 changed.

Citations:
- Page 2 · 2. STUDY OBJECTIVES AND ENDPOINTS: “Change from baseline in HbA1c at Week 24 compared with placebo.”
- Page 3 · 3. ELIGIBILITY CRITERIA: “Age 21 years or older at the time of informed consent.”
- Page 3 · 3. ELIGIBILITY CRITERIA: “Known history of type 1 diabetes.”
- Page 4 · 4. STUDY SCHEDULE AND ASSESSMENTS: “Visit 1 — Screening (Day -14 to -7): Informed consent; Demographics; Vital signs; Safety labs.”

Structured data: `{"counts": {"total": 32, "inclusion": 8, "exclusion": 7, "visits": 6, "endpoints": 3, "safety": 5, "data": 3, "checklist": 15, "chunks": 20}, "total_rules": 32, "chunks": 20, "checklist_tasks": 15, "amendment": true, "change_stats": {"added": 2, "removed": 0, "changed": 6, "total": 8}}`

**#4 · Frontend Developer Agent → QA Tester Agent** (`frontend_developer` → `qa_tester`)  
Kind: **handoff** (Handoff) · confidence: **0.92** · subject: **Workspace screens are ready for QA**

The workspace can show all 32 rules with citation chips, a checklist of 15 tasks, and a patient review panel. Status always has a text label as well as a color. I am sending this to QA for a citation and safety check.

Structured data: `{"screens": ["Overview", "Rules", "Checklist", "Patients", "Amendments", "Agents", "Audit"], "citation_chips": true, "text_status_labels": true, "keyboard_focus": true, "checklist_tasks": 15}`

**#5 · QA Tester Agent → Backend Developer Agent** (`qa_tester` → `backend_developer`)  
Kind: **disagreement** (Disagreement) · confidence: **0.9** · subject: **Block auto-approval for I8**

I checked 32 rules for HT-301 2.0 Amendment 1 and found 1 issue(s). Rule(s) I8 need human judgment or score below the confidence threshold. I disagree with auto-approval: every uncertain screening must go to a named human reviewer.

Citations:
- Page 3 · 3. ELIGIBILITY CRITERIA: “Investigator believes the participant is likely to adhere to the study schedule and visit plan.”

Structured data: `{"issues": [{"type": "low_confidence", "severity": "fix", "code": "I8", "confidence": 0.6, "detail": "Needs human judgment: this criterion is not machine-checkable."}], "merge_gate": "blocked_until_fix", "requested_fix": "route uncertain screenings to human review and block uncited rules", "rules_checked": 32}`

**#6 · Backend Developer Agent → QA Tester Agent** (`backend_developer` → `qa_tester`)  
Kind: **fix** (Fix) · confidence: **0.95** · subject: **Fix applied: uncertain cases go to human review**

Fix applied. The screening gate now marks any patient with an uncertain rule as needs_review, so I8 can never be auto-approved. 1 low confidence rule(s) remain flagged for a named human reviewer before any patient is marked eligible.

Citations:
- Page 3 · 3. ELIGIBILITY CRITERIA: “Investigator believes the participant is likely to adhere to the study schedule and visit plan.”

Structured data: `{"fix": "screening_uncertain_gate", "flagged_codes": ["I8"], "invalid_codes": [], "auto_approve": false, "requires_named_reviewer": true}`

**#7 · QA Tester Agent → Compliance and Audit Agent** (`qa_tester` → `compliance_auditor`)  
Kind: **approval** (Approval) · confidence: **0.93** · subject: **Re-check passed: human review gate is in place**

Re-check complete. The human review gate is in place and tested, and uncited rules would be blocked. I approve the technical result. 1 item(s) still need a human decision before any patient can be eligible.

Citations:
- Page 3 · 3. ELIGIBILITY CRITERIA: “Investigator believes the participant is likely to adhere to the study schedule and visit plan.”

Structured data: `{"approved": true, "gate_verified": true, "remaining_human_review": ["I8"], "merge_gate": "pass_with_conditions"}`

**#8 · Compliance and Audit Agent → Product Manager Agent** (`compliance_auditor` → `product_manager`)  
Kind: **approval** (Approval) · confidence: **0.95** · subject: **Approved with conditions: human review required**

I checked citations and decisions for HT-301 2.0 Amendment 1. All 32 rules have a valid page citation, so coverage is 100%. 1 low confidence item(s) (I8) need a named human reviewer before any patient can be marked eligible. I logged this decision in the audit trail.

Citations:
- Page 3 · 3. ELIGIBILITY CRITERIA: “Investigator believes the participant is likely to adhere to the study schedule and visit plan.”

Structured data: `{"decision": "approved_with_conditions", "citation_coverage": 1.0, "low_confidence_codes": ["I8"], "conditions": ["A named reviewer must accept or reject every flagged item."], "logged": true}`

**#9 · Compliance and Audit Agent → all** (`compliance_auditor` → `all`)  
Kind: **flag** (Flag for human review) · confidence: **0.95** · subject: **Human review queue: 1 rule(s) flagged**

Open human review items: I8. These rules cannot auto-approve a patient. A reviewer must accept or reject each flagged item and add a note, and the decision will be logged.

Citations:
- Page 3 · 3. ELIGIBILITY CRITERIA: “Investigator believes the participant is likely to adhere to the study schedule and visit plan.”

Structured data: `{"flagged_codes": ["I8"], "open_review_count": 1, "requires_human": true}`

### Clean run: all six agents agree

Protocol **HT-402** version **2.0 Amendment 1** · run #4 · 6 messages

| # | From | To | Kind | Subject | Confidence |
| --- | --- | --- | --- | --- | --- |
| 1 | Product Manager Agent | Architect Agent | proposal | Stories ready for HT-402 2.0 Amendment 1 | 0.93 |
| 2 | Architect Agent | Backend Developer Agent | decision | Versioned design is ready | 0.94 |
| 3 | Backend Developer Agent | Frontend Developer Agent | handoff | Extraction and RAG index are ready | 0.96 |
| 4 | Frontend Developer Agent | QA Tester Agent | handoff | Workspace screens are ready for QA | 0.92 |
| 5 | QA Tester Agent | Compliance and Audit Agent | review | QA pass: citations are complete | 0.92 |
| 6 | Compliance and Audit Agent | Product Manager Agent | approval | Approved: every rule has a valid citation | 0.96 |

Message bodies from the clean run:

- **#1 Stories ready for HT-402 2.0 Amendment 1** — I read 10 Jira-style tickets (PROTO-101 to PROTO-110) and set 7 as P0 for this huddle. For HT-402 2.0 Amendment 1, the priority is trusted extraction with page citations, a clear site checklist, and a human review gate for anything uncertain.
- **#2 Versioned design is ready** — I mapped the P0 stories to our versioned design. Rules, checklist items, and RAG chunks are stored per protocol version, so every amendment compares cleanly with the last active version. The API returns citations with every rule, screening check, and answer.
- **#3 Extraction and RAG index are ready** — Extraction for HT-402 2.0 Amendment 1 is ready: 11 eligibility rules, 6 visits, 4 endpoints, 4 safety rules, and 3 data rules. Every rule stores a page and a quote from that page. The RAG index has 19 chunks. The amendment diff found 7 changes: 2 added, 0 removed, 5 changed.
- **#4 Workspace screens are ready for QA** — The workspace can show all 28 rules with citation chips, a checklist of 14 tasks, and a patient review panel. Status always has a text label as well as a color. I am sending this to QA for a citation and safety check.
- **#5 QA pass: citations are complete** — I checked 28 rules for HT-402 2.0 Amendment 1. Every rule has a page and a quote on that page. No low confidence rules were found. I approve the technical result and send it to compliance.
- **#6 Approved: every rule has a valid citation** — I checked citations and decisions for HT-402 2.0 Amendment 1. All 28 rules have a valid page citation, so coverage is 100%. No low confidence rules were found. Every rule check still shows its citation to the reviewer. I logged this decision in the audit trail.

## 6. Compliance block example

The compliance agent blocks a version when a rule citation is missing or
does not match the page. This example feeds the real agent graph a broken
citation and shows what it returns.

- Decisions returned: **blocked**
- Messages: **8**

- **Architect Agent → Backend Developer Agent** (`decision`): Versioned design is ready — I mapped the P0 stories to our versioned design. Rules, checklist items, and RAG chunks are stored per protocol version, so every amendment compares cleanly with the last active version. The API returns citations with every rule, screening check, and answer.
- **QA Tester Agent → Backend Developer Agent** (`disagreement`): Block merge: 1 rule(s) lack a valid citation — I checked 28 rules for HT-402 2.0 Amendment 1 and 1 rule(s) have a missing or invalid page citation: I1. I disagree with release until every rule cites its page.
- **QA Tester Agent → Compliance and Audit Agent** (`approval`): Re-check passed: human review gate is in place — Re-check complete. The human review gate is in place and tested, and uncited rules would be blocked. I approve the technical result. 0 item(s) still need a human decision before any patient can be eligible.
- **Compliance and Audit Agent → Product Manager Agent** (`flag`): Blocked: citations are missing — I cannot approve HT-402 2.0 Amendment 1. 1 rule(s) have a missing or invalid citation: I1. Citation coverage is 96%. I logged this decision in the audit trail.

## 7. Citation and audit checks

Every rule was checked against the actual PDF page text.

| Protocol | Version | Rules | Valid citations | Invalid citations | Citation coverage | Checked messages | Valid message citations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| HT-301 | 2.0 Amendment 1 | 32 | 32 | 0 | 100.0% | 6 | 6 |
| HT-402 | 2.0 Amendment 1 | 28 | 28 | 0 | 100.0% | 3 | 3 |
| HT-501 | 2.0 Amendment 1 | 28 | 28 | 0 | 100.0% | 3 | 3 |
| HT-601 | 2.0 Amendment 1 | 28 | 28 | 0 | 100.0% | 3 | 3 |

Rule citations: **116 of 116 valid** (100.0%). Agent messages with citations: **15 of 15 valid**.

### Human review queue

Low confidence rules and uncertain screening results stop for a named person.
The system never auto-approves them.

| Review | Kind | Protocol | Version | Title | Confidence | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | rule | HT-301 | 1.0 Original | I8 needs human review | 0.6 | open (old version, kept for history) |
| 2 | rule | HT-301 | 2.0 Amendment 1 | I8 needs human review | 0.6 | open (active) |
| 3 | screening | HT-301 | 2.0 Amendment 1 | SYN-001 needs human review | 0.6 | open (active) |

The workspace only shows open reviews for the active version, so the old
version review stays in history but does not block the current amendment.

### Example human decision (run in the throwaway database)

A named reviewer resolved one screening review using the real review service.
These audit rows were written by that action:

| Audit row | Actor | Action | Summary | Confidence |
| --- | --- | --- | --- | --- |
| 84 | Dr. Maya Chen | review_resolved | Dr. Maya Chen accepted the screening review for SYN-001. | 1.0 |

### Audit trail totals after seeding

| Action | Rows |
| --- | --- |
| `agent_message` | 24 |
| `agent_run_completed` | 8 |
| `checklist_generated` | 8 |
| `compliance_decision` | 8 |
| `extraction_completed` | 8 |
| `rag_indexed` | 8 |
| `amendment_diffed` | 4 |
| `amendment_uploaded` | 4 |
| `protocol_uploaded` | 4 |
| `screening_run` | 4 |
| `review_flagged` | 3 |
| `review_resolved` | 1 |

Every upload, screening, review decision, checklist change, amendment,
agent message, and answer writes an audit row with a timestamp and actor.
The app also exports the full audit trail as JSON.
