# ProtocolPilot QA report

This report records what QA tested, what passed, what failed, and what was fixed.
All data is synthetic. Every number below comes from a real local run or a CI run.

## 1. Test suites

| Check | Where it runs | Result |
| --- | --- | --- |
| Repo hygiene (no env files, no secrets) | CI job `Repo hygiene` | Pass |
| Backend tests with coverage | CI job `Backend tests and coverage` | 61 passed, 2 skipped on SQLite, 94.3% coverage |
| PostgreSQL + pgvector tests | CI job `Postgres + pgvector tests` | Runs the full suite on `pgvector/pgvector:pg16` with no skips |
| Frontend lint, unit tests, build | CI job `Frontend tests and build` | ESLint clean, 22 tests passed, 66 static pages built |
| Evaluation accuracy gate | CI job `Evaluation accuracy gate` | Fails below 95% for eligibility, citations, visits, or amendment F1 |
| Browser smoke test | CI job `Browser smoke test` | Runs the Playwright flow against a live API and static frontend |
| Combined test pass rate | `backend/scripts/run_eval.py` | 83 of 83 executed tests passed (61 backend + 22 frontend) |

The two skipped backend tests are PostgreSQL-only checks. They are skipped on
SQLite by design and run in the Postgres CI job.

Backend tests include the OCR fallback tests (Tesseract), the demo session and
role tests, the rate-limit test, the LLM adapter tests with fake provider
clients, the MCP tool tests, the brand-name check, and YAML checks for Docker
Compose, Render, and Kubernetes manifests.

## 2. Browser smoke test

`demo/ui_smoke.py` drives the real UI with Playwright and checks:

1. Home loads 4 seeded protocols, shows the live API pill, and signs in the
   default Coordinator demo session.
2. Upload of `HT-301_v1.0.pdf` runs the pipeline and opens the workspace.
3. Screening all patients gives results and flags SYN-001 for human review.
4. Switching to the Reviewer demo session and resolving the screening review
   saves and audits it.
5. Switching back to Coordinator and ticking a checklist item saves and adds an
   audit row.
6. Uploading `HT-301_v2.0_amendment.pdf` detects 8 changes.
7. The agent transcript shows a disagreement, a fix, approvals, and a flag.
8. The audit trail lists the new rows and exports a JSON file.
9. Ask returns a cited answer and an honest "not found" reply for a missing fact.
10. The agents page shows 6 roster cards and the stored transcript.
11. The about page shows the exact stack, tools used (including MCP), evaluation table, seven docs, and video card.
12. Mobile layouts at 390 px do not overflow on home, workspace, or patients.
13. When the API is blocked, reads fall back to the synthetic snapshot with a clear banner. When the API answers again, the page retries and switches back to live data without a reload.

Local result: all 13 steps passed, 0 page errors, 0 console errors.
Screenshots from the run are saved in `demo/raw/screens/` (not tracked).

## 3. Findings and fixes

| Finding | Found by | Fix | Where |
| --- | --- | --- | --- |
| Header button said "Screen 12 patients" even though the count should come from the API | QA review of PR #14 | Button and patients copy use `protocol.counts.patients_total` | `e98243f` on PR #14 |
| About page showed test coverage as "n/a" | QA integration run | Frontend reads `tests.coverage` and shows backend and frontend counts | QA branch |
| Evaluation report only counted backend tests | QA integration run | `run_eval.py` runs Vitest too and reports combined pass rate | QA branch |
| Static export wrote prefetch payloads as folders, so client prefetch got 404s | Browser smoke console log | `flatten-prefetch.mjs` copies payloads to the dotted names the client asks for | PR #14 |
| Vitest config used `__dirname` in an ESM file and printed a warning | Local test run | Use `fileURLToPath(import.meta.url)` | QA branch |
| Worker log used reserved field name `message` | Backend tests | Log field renamed to `detail` | PR #13 follow-up |
| Citation text compare failed on a trailing period | Backend tests | `normalize_for_match` strips trailing spaces and periods | PR #13 follow-up |
| `docs/ARCHITECTURE.md` said the queue ran uploads | QA review of PR #16 | Docs now say uploads run inline and Redis is the event queue | PR #16 |
| `render.yaml` used the deprecated `redis` type | QA review of PR #17 | Service type changed to `keyvalue` | `a1ed006` on PR #17 |
| `docs/COMPLIANCE.md` listed the confidence threshold as 0.8 | QA review of PR #16 | Threshold corrected to 0.75 to match the code | `93082f9` on PR #16 |
| Scanned PDFs with no text layer were rejected | Limitation review | Added Tesseract OCR fallback with `ocr_pages` metadata and audit details | OCR branch |
| Write routes had no identity or role checks | Limitation review | Added demo sessions, signed tokens, Coordinator/Reviewer roles, and per-IP rate limits | Auth branch |
| Public CORS allowed any origin by default | Limitation review | Default CORS list now allows local dev and the GitHub Pages origin only | Config change |
| Offline extractor only accepted one heading and marker style | Limitation review | Added heading, marker, wrapped visit, and combined safety/data styles plus tests | Extractor branch |
| LLM adapters were not covered by tests | Limitation review | Added mock provider, token cost, failure, provider builder, and worker tests | LLM test file |
| YAML manifests were only checked by file existence | Limitation review | Compose, Render, and Kubernetes YAML are parsed in tests; Compose also checked with `docker compose config` | Infra test file |
| Public MCP access was missing | Application review | Added a working read-only MCP tool server with stdio demo and tests | `backend/app/mcp_server.py`, `demo/mcp_demo.py`, `test_mcp.py` |
| Render blueprint had a paid-only worker and no PORT support | Deployment review | Blueprint now creates the API, Postgres 16, and Key Value on free plans; Docker CMD uses `${PORT:-8000}` and PostgreSQL URLs normalize to psycopg 3 | `render.yaml`, `backend/Dockerfile`, `backend/app/db.py` |
| Live backend ran through a temporary tunnel and free Render Postgres expires after 30 days | Deployment review | Deployed the API and Key Value on Render free with Neon free Postgres; `render.yaml` now keeps `DATABASE_URL` in the Render dashboard and an infra test checks that no database or secret is hardcoded | `render.yaml`, `backend/tests/test_infra_assets.py`, `README.md`, `infra/README.md` |
| Free Render API sleeps after idle time, so the old 15 second read timeout showed snapshot mode before the API could wake | Deployment review | Read timeout raised to 75 seconds, write timeouts raised to match wake-up time, and the shell shows a "Waking the live API" notice after 3 seconds; added a Vitest test for a 55 second wake-up | `frontend/src/lib/api.ts`, `frontend/src/components/Shell.tsx`, `frontend/src/lib/api.test.ts` |
| Snapshot mode stayed on screen forever after one failed health check, even after the free API woke up. A page loaded while the API was asleep could show "live API is not reachable" until a manual reload. The About page still mentioned a temporary tunnel. | User report and browser check | The shell retries the health check with growing pauses, rechecks when the tab comes back online or visible, and switches pages back to live data when the API answers. Gateway errors (502, 503, 504) use the snapshot fallback too. Reconnect tests, a manual "Try now" button, and the browser smoke test cover the recovery. Stale tunnel text was replaced with the Render and Neon setup. | `frontend/src/lib/api.ts`, `frontend/src/components/Shell.tsx`, `frontend/src/lib/useApiReconnect.ts`, `frontend/src/app/about/page.tsx`, `demo/ui_smoke.py` |
| Old project name appeared in early commits | Name review | Verified all current files use ProtocolPilot and added a brand-name test | `test_brand_name_is_consistent` |

QA also reviewed the OCR, demo session, extractor, MCP, and documentation
changes. The latest full run of `backend/scripts/run_eval.py` passed all 83
executed tests with 94.3% backend coverage.

## 4. Known limits

- The labeled dataset has 4 base protocols and 4 amendments. High scores show
  the pipeline works as designed. Real protocols will be much harder.
- The default extractor is deterministic and offline. It does not call an LLM,
  so cost per document is $0.0000 and results repeat exactly. Provider adapters
  are tested with fake clients only.
- Demo login uses two synthetic accounts and signed tokens. It is not SSO or
  MFA, and rate limits are in memory per API process.
- The browser smoke test runs on every pull request, but it uses a local
  SQLite database, not the deployed backend. Automated checks run in Chromium.
- The public static site shows read-only snapshot data while the API is asleep or
  unreachable and keeps retrying in the background. Writes always need the API
  and never pretend to save.
- OCR is read with Tesseract and OCR pages are recorded, but OCR output still
  needs human review for clinical documents.
