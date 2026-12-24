# ProtocolPilot QA report

This report records what QA tested, what passed, what failed, and what was fixed.
All data is synthetic. Every number below comes from a real local run or a CI run.

## 1. Test suites

| Check | Where it runs | Result |
| --- | --- | --- |
| Repo hygiene (no env files, no secrets) | CI job `Repo hygiene` | Pass |
| Backend tests with coverage | CI job `Backend tests and coverage` | 42 passed, 2 skipped on SQLite, 92.4% coverage |
| PostgreSQL + pgvector tests | CI job `Postgres + pgvector tests` | Runs the full suite on `pgvector/pgvector:pg16` with no skips |
| Frontend lint, unit tests, build | CI job `Frontend tests and build` | ESLint clean, 17 tests passed, 66 static pages built |
| Evaluation accuracy gate | CI job `Evaluation accuracy gate` | Fails below 95% for eligibility, citations, visits, or amendment F1 |
| Browser smoke test | CI job `Browser smoke test` | Runs the Playwright flow against a live API and static frontend |
| Combined test pass rate | `backend/scripts/run_eval.py` | 59 of 59 executed tests passed (42 backend + 17 frontend) |

The two skipped backend tests are PostgreSQL-only checks. They are skipped on
SQLite by design and run in the Postgres CI job.

## 2. Browser smoke test

`demo/ui_smoke.py` drives the real UI with Playwright and checks:

1. Home loads 4 seeded protocols and shows the live API pill.
2. Upload of `HT-301_v1.0.pdf` runs the pipeline and opens the workspace.
3. Screening all patients gives results and flags SYN-001 for human review.
4. Resolving the screening review with a named reviewer saves and audits it.
5. Ticking a checklist item saves and adds an audit row.
6. Uploading `HT-301_v2.0_amendment.pdf` detects 8 changes.
7. The agent transcript shows a disagreement, a fix, approvals, and a flag.
8. The audit trail lists the new rows and exports a JSON file.
9. Ask returns a cited answer and an honest "not found" reply for a missing fact.
10. The agents page shows 6 roster cards and the stored transcript.
11. The about page shows the exact stack, tools used, evaluation table, docs, and video card.
12. Mobile layouts at 390 px do not overflow on home, workspace, or patients.
13. When the API is blocked, reads fall back to the synthetic snapshot with a clear banner.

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

QA also left one docs follow-up for the compliance branch: `docs/ARCHITECTURE.md`
should say that uploads run inline in the API and that Redis is the event queue,
so the wording matches the code.

## 4. Known limits

- The labeled dataset has 4 base protocols and 4 amendments. High scores show
  the pipeline works as designed. Real protocols will be much harder.
- The default extractor is deterministic and offline. It does not call an LLM,
  so cost per document is $0.0000 and results repeat exactly.
- The browser smoke test runs on every pull request, but it uses a local
  SQLite database, not the deployed backend.
- The public static site can only show read-only snapshot data when the API is
  unreachable. Writes always need the API and never pretend to save.
