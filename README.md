# ProtocolPilot

**Clinical trial protocol operations, from long PDF to cited site work.**

ProtocolPilot reads a synthetic clinical trial protocol PDF and turns it into
cited eligibility rules, visit schedules, endpoints, safety rules, and data
rules. It builds a site checklist, screens synthetic patients, sends uncertain
items to a human review queue, detects amendment changes, and keeps an audit
trail. Six agents work together through structured messages, including a real
disagreement, a fix, and a compliance flag.

> **All data is synthetic.** No real patient data, no PHI, and no clinical use.
> This is a demo and evaluation project, not a medical device.

## At a glance

| Metric | Result |
| --- | --- |
| Eligibility extraction accuracy | **100.0%** (F1 100.0%, 92 true positives) |
| Citation accuracy | **100.0%** (224 of 224 rules) |
| Visit schedule accuracy | **100.0%** (48 of 48 visits) |
| Amendment change detection F1 | **100.0%** (exact set match 100.0%) |
| Tests | **83 of 83 passed** (61 backend + 22 frontend; 94.3% backend coverage) |
| Median document latency | **85.9 ms** per document |
| Cost per document | **$0.0000** (offline mode, 0 tokens) |

## Problem

Clinical trial protocols are long PDF documents. Site teams read them by hand to
build eligibility checklists, visit schedules, site tasks, and data rules. This
manual work is slow, easy to misread, and hard to audit. When an amendment
arrives, teams compare old and new versions by hand, which causes errors and
delays. Reviewers also need to see where each rule came from and which
uncertain items need a human decision.

## What ProtocolPilot solves

ProtocolPilot turns a synthetic protocol PDF into cited, reviewable site work in
one place:

- **Reads the protocol for the team.** It extracts eligibility rules, visit
  schedules, endpoints, safety rules, and data rules, and keeps the page citation
  for every rule.
- **Turns rules into site work.** It builds a role-based site checklist from the
  extracted rules, with priority, timing, source page, and quote.
- **Screens synthetic patients and stops at uncertainty.** Clear rules pass or
  fail automatically. Uncertain rules or borderline checks go to a human review
  queue instead of being guessed.
- **Finds amendment changes.** It compares a new protocol version with the active
  one and lists added, removed, and changed rules with old and new text.
- **Keeps the work auditable.** Every upload, decision, checklist update, review,
  answer, and amendment is logged, and evaluation metrics show accuracy, latency,
  test coverage, and cost.

## Live links

| What | Link |
| --- | --- |
| **Live app** (GitHub Pages) | https://fetachino.github.io/Protocol-Pilot/ |
| **Demo video** (MP4, 93 seconds) | https://fetachino.github.io/Protocol-Pilot/demo/protocolpilot-demo.mp4 |
| Demo video in the repo | [`frontend/public/demo/protocolpilot-demo.mp4`](frontend/public/demo/protocolpilot-demo.mp4) |
| **Public backend API** (Render) | https://protocolpilot-api.onrender.com/health |
| API interactive docs | https://protocolpilot-api.onrender.com/docs |
| Example protocol workspace | https://fetachino.github.io/Protocol-Pilot/protocols/1/ |
| Field guide (about, metrics, stack) | https://fetachino.github.io/Protocol-Pilot/about/ |
| **GitHub repo** | https://github.com/fetachino/Protocol-Pilot |

The frontend is hosted on GitHub Pages. The public backend runs on a Render free
web service with a Neon free PostgreSQL database (pgvector) and a Render Key
Value instance for the event queue. Render free instances sleep after idle time,
so the first request can take about 50 seconds. When the backend is unreachable,
the UI shows a read-only snapshot banner and never pretends a write was saved.
See [Deployment](#deployment) for the hosting setup.

---

## What it does

1. **Upload a synthetic protocol PDF.** The pipeline reads every page, falls back
   to Tesseract OCR for image-only pages, extracts rules with page numbers and
   short quotes, chunks pages for RAG, and runs the six-agent huddle.
2. **Read the cited rules.** Eligibility, visits, endpoints, safety, and data
   rules each carry a page citation. Low-confidence rules are marked.
3. **Work the site checklist.** Rules become tasks with an owner role, timing,
   priority, source rule code, page, and quote. Ticking a task writes an audit
   event.
4. **Screen synthetic patients.** Twelve synthetic patients get pass, fail, or
   uncertain checks per rule. Clear rules pass or fail automatically. Uncertain
   items stop at a human review gate.
5. **Resolve human review.** A named reviewer accepts or rejects flagged items
   with a note. Every decision is stored and audited.
6. **Upload an amendment.** ProtocolPilot compares the new PDF with the active
   version and lists added, removed, and changed rules with old text, new text,
   changed fields, and citations.
7. **Ask cited questions.** Answers come with page citations, or a "no clear
   answer found" reply. Uncited protocol claims are never returned.
8. **Inspect the audit trail and metrics.** Every upload, extraction, agent
   decision, checklist update, review, answer, and amendment is logged. The
   audit trail exports as JSON. Logs, latency, token cost, accuracy, and test
   coverage are visible in the app and in `/metrics`.
9. **Use role-based demo sessions.** The live app starts a synthetic Study
   Coordinator session. Switch to the Principal Reviewer to resolve clinical
   reviews. Writes require a signed token with the right role, and the API
   applies rate limits and a tighter CORS origin list.
10. **Connect through the MCP tool server.** `backend/app/mcp_server.py` uses the
    official MCP Python SDK to expose read-only protocol tools over stdio:
    list protocols, read cited rules, ask protocol questions, read the site
    checklist, and read the evaluation summary. Run `python demo/mcp_demo.py`
    for an end-to-end MCP demo. Details are in [docs/MCP.md](docs/MCP.md).

---

## Demo video

[![ProtocolPilot demo video preview](demo/screenshots/09-demo-video.png)](https://fetachino.github.io/Protocol-Pilot/demo/protocolpilot-demo.mp4)

**[Watch the demo video (MP4, 93 seconds)](https://fetachino.github.io/Protocol-Pilot/demo/protocolpilot-demo.mp4)**

The video walks through the main flow on the live app: the problem, protocol
upload, agent huddle, site checklist, patient screening, amendment changes,
audit trail, and evaluation metrics. It also plays on the
[Field guide page](https://fetachino.github.io/Protocol-Pilot/about/#demo).

---

## Screenshots

Screenshots from the live app.

| Dashboard | Protocol workspace |
| --- | --- |
| ![Dashboard with four seeded synthetic protocols](demo/screenshots/01-dashboard.png) | ![Protocol workspace overview with counts and human gates](demo/screenshots/02-workspace.png) |
| **Agent huddle** | **Site checklist** |
| ![Agent messages showing QA disagreement, backend fix, and review flag](demo/screenshots/03-agents-huddle.png) | ![Site checklist tasks with owners, timing, and citations](demo/screenshots/04-checklist.png) |
| **Patient screening** | **Amendment changes** |
| ![SYN-001 flagged for human review with cited rule checks](demo/screenshots/05-patient-screening.png) | ![HT-301 amendment with eight added, removed, and changed rules](demo/screenshots/06-amendment-diff.png) |
| **Audit trail** | **Evaluation metrics** |
| ![Audit trail rows and export button](demo/screenshots/07-audit-trail.png) | ![Field guide evaluation table with accuracy, tests, latency, and cost](demo/screenshots/08-evaluation.png) |

---

## Architecture

![ProtocolPilot architecture diagram](docs/architecture.svg)

**Request flow:**

1. **Browser:** Next.js static export with React and TypeScript, hosted on
   GitHub Pages. It talks to the FastAPI backend over HTTPS JSON and file upload.
2. **FastAPI:** One upload endpoint reads the PDF, extracts cited rules, builds
   the checklist, indexes page chunks, and starts the agent huddle. Uploads run
   inline in the API request so errors reach the user right away. Demo session
   tokens and role checks protect write routes; a sliding-window limiter caps
   requests per client IP.
3. **Extraction and RAG:** pypdf reads page text. Image-only pages fall back to
   Tesseract OCR. Rules are parsed by section with page number, quote, and
   confidence, and the extractor accepts several heading and marker styles.
   LangChain splitter chunks pages and embeddings go to PostgreSQL with pgvector
   (SQLite cosine locally).
4. **Agent huddle:** A LangGraph StateGraph runs the six agents. Each node adds
   structured messages. QA can disagree and ask for a fix; the backend applies
   the fix and QA re-checks; compliance approves with conditions or blocks.
5. **Data and audit:** PostgreSQL or SQLite stores protocols, versions, rules,
   chunks, checklists, screenings, reviews, amendments, changes, agent runs,
   messages, audit events, metric events, and LLM call records. A Redis list
   carries audit and request events to the event worker (`python -m app.worker`).
   S3 storage is optional. JSON logs, Prometheus metrics, and the evaluation
   report make the system observable.
6. **Analytics option:** `backend/scripts/export_analytics.py` writes CSV tables
   and `infra/databricks/load_unity_catalog.py` loads them into Delta tables in
   Databricks Unity Catalog.

Read more in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and
[docs/API.md](docs/API.md).

### The six-agent workflow

```mermaid
flowchart LR
    START((start)) --> PM[Product Manager]
    PM --> AR[Architect]
    AR --> BE[Backend Developer]
    BE --> FE[Frontend Developer]
    FE --> QA[QA Tester]
    QA -->|needs fix| BF[Backend Fix]
    BF --> QA2[QA Re-check]
    QA -->|clean| CO[Compliance and Audit]
    QA2 --> CO
    CO --> END((end))
```

Every message has a sender, receiver, kind, subject, body, structured payload,
citations, and confidence. Kinds include `proposal`, `decision`, `handoff`,
`review`, `disagreement`, `fix`, `flag`, and `approval`.

- A clean protocol produces 6 messages.
- A low-confidence rule produces 9 messages: disagreement, fix, re-check,
  approvals, and a human review flag.
- A rule with an invalid citation makes compliance block the run.

See messages, disagreements, fixes, and review flags in the app's **Agents**
tab and in [docs/AGENT_LOG.md](docs/AGENT_LOG.md).

---

## Agent roles

| Agent | Branch | What it does in ProtocolPilot |
| --- | --- | --- |
| **Product Manager Agent** | `agent/product-manager` | Reads Jira-style GitHub Issues and writes the PRD, user stories, acceptance criteria, and priorities. |
| **Architect Agent** | `agent/architect` | Designs the API, database, agent workflow, system diagram, deployment shape, and README. |
| **Backend Developer Agent** | `agent/backend` | Builds PDF ingestion, RAG, extraction, screening, amendment diff, APIs, and agent graph. |
| **Frontend Developer Agent** | `agent/frontend` | Builds the dashboard, protocol workspace, review flow, and field guide. |
| **QA Tester Agent** | `agent/qa` | Writes and runs tests, builds the labeled evaluation, checks accuracy, and blocks bad merges. |
| **Compliance and Audit Agent** | `agent/compliance` | Checks every rule and answer has a citation, logs decisions, and flags low-confidence items for human review. |

The agent team talks with structured messages. Complete messages and review
history are in [docs/AGENT_LOG.md](docs/AGENT_LOG.md).

---

## GitHub process

Repository workflow:

- **GitHub Issues as Jira tickets:** Issues #1 to #10 with IDs PROTO-101 to
  PROTO-110. See the [ticket board](docs/PRD.md#7-ticket-board) and
  [GitHub Issues](https://github.com/fetachino/Protocol-Pilot/issues?q=is%3Aissue).
- **One branch per agent:** `agent/product-manager`, `agent/architect`,
  `agent/backend`, `agent/frontend`, `agent/qa`, `agent/compliance`, plus
  `agent/infra` for deployment and infrastructure assets.
- **Pull requests with QA review and CI before merge:** each PR has a QA review
  comment, a re-check when a fix was requested, and passing GitHub Actions
  checks. The PR list is in [docs/AGENT_LOG.md](docs/AGENT_LOG.md) and on
  [GitHub Pull requests](https://github.com/fetachino/Protocol-Pilot/pulls?q=is%3Apr).
- **Small clear commits:** each PR is split into focused commits such as
  `feat(backend): ...`, `fix(patient count labels): ...`, and
  `docs(compliance): ...`.
- **CI checks on every pull request:** repo hygiene (no env files or secrets),
  backend tests with coverage, PostgreSQL + pgvector tests, frontend lint,
  Vitest, and static build, evaluation accuracy gate, and a Playwright browser
  smoke test.

---

## Skills and technology stack

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=plastic&logo=python&logoColor=white&labelColor=2d333b)
![SQL](https://img.shields.io/badge/SQL-PostgreSQL%2016-4169E1?style=plastic&logo=postgresql&logoColor=white&labelColor=2d333b)
![Java](https://img.shields.io/badge/Java-plus%20skill-007396?style=plastic&logo=openjdk&logoColor=white&labelColor=2d333b)
![Scala](https://img.shields.io/badge/Scala-plus%20skill-DC322F?style=plastic&logo=scala&logoColor=white&labelColor=2d333b)
![R](https://img.shields.io/badge/R-plus%20skill-276DC3?style=plastic&logo=r&logoColor=white&labelColor=2d333b)  
![FastAPI](https://img.shields.io/badge/FastAPI-backend%20APIs-009688?style=plastic&logo=fastapi&logoColor=white&labelColor=2d333b)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?style=plastic&logo=pydantic&logoColor=white&labelColor=2d333b)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=plastic&logo=postgresql&logoColor=white&labelColor=2d333b)
![Redis](https://img.shields.io/badge/Redis-event%20queue-DC382D?style=plastic&logo=redis&logoColor=white&labelColor=2d333b)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2-D71F00?style=plastic&logo=sqlalchemy&logoColor=white&labelColor=2d333b)  
![React](https://img.shields.io/badge/React-19-61DAFB?style=plastic&logo=react&logoColor=white&labelColor=2d333b)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?style=plastic&logo=typescript&logoColor=white&labelColor=2d333b)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?style=plastic&logo=nextdotjs&logoColor=white&labelColor=2d333b)
![LangGraph](https://img.shields.io/badge/LangGraph-6--agent%20graph-1C3C3C?style=plastic&logo=langgraph&logoColor=white&labelColor=2d333b)
![LangChain](https://img.shields.io/badge/LangChain-RAG-1C3C3C?style=plastic&logo=langchain&logoColor=white&labelColor=2d333b)
![MCP](https://img.shields.io/badge/MCP-tool%20server-6B4EFF?style=plastic&labelColor=2d333b)
![pgvector](https://img.shields.io/badge/pgvector-vector%20search-4B8BBE?style=plastic&labelColor=2d333b)  
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?style=plastic&logo=docker&logoColor=white&labelColor=2d333b)
![Kubernetes](https://img.shields.io/badge/Kubernetes-manifests-326CE5?style=plastic&logo=kubernetes&logoColor=white&labelColor=2d333b)
![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-CI%2FCD-2088FF?style=plastic&logo=githubactions&logoColor=white&labelColor=2d333b)
![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-hosting-222222?style=plastic&logo=githubpages&logoColor=white&labelColor=2d333b)  
![AWS](https://img.shields.io/badge/AWS-cloud-FF9900?style=plastic&logo=amazonwebservices&logoColor=white&labelColor=2d333b)
![S3](https://img.shields.io/badge/S3-storage-569A31?style=plastic&logo=amazons3&logoColor=white&labelColor=2d333b)
![Lambda](https://img.shields.io/badge/Lambda-event%20worker-FF9900?style=plastic&logo=awslambda&logoColor=white&labelColor=2d333b)
![ECS](https://img.shields.io/badge/ECS-Fargate-FF9900?style=plastic&logo=amazonecs&logoColor=white&labelColor=2d333b)
![IAM](https://img.shields.io/badge/IAM-least%20privilege-DD344C?style=plastic&labelColor=2d333b)
![CloudWatch](https://img.shields.io/badge/CloudWatch-logs%20%2B%20alarms-FF4F8B?style=plastic&logo=amazoncloudwatch&logoColor=white&labelColor=2d333b)  
![Databricks](https://img.shields.io/badge/Databricks-data%20platform-FF3621?style=plastic&logo=databricks&logoColor=white&labelColor=2d333b)
![Unity Catalog](https://img.shields.io/badge/Unity%20Catalog-governed%20tables-FF3621?style=plastic&labelColor=2d333b)
![OpenAI](https://img.shields.io/badge/OpenAI-LLM%20API-412991?style=plastic&logo=openai&logoColor=white&labelColor=2d333b)
![Azure OpenAI](https://img.shields.io/badge/Azure%20OpenAI-LLM%20API-0078D4?style=plastic&logo=microsoftazure&logoColor=white&labelColor=2d333b)
![Anthropic](https://img.shields.io/badge/Anthropic-LLM%20API-D4A27F?style=plastic&logo=anthropic&logoColor=white&labelColor=2d333b)
![Amazon Bedrock](https://img.shields.io/badge/Amazon%20Bedrock-LLM%20API-FF9900?style=plastic&logo=amazonbedrock&logoColor=white&labelColor=2d333b)  
![GitHub Issues](https://img.shields.io/badge/GitHub%20Issues-Jira--style%20tickets-181717?style=plastic&logo=github&logoColor=white&labelColor=2d333b)
![GitHub CLI](https://img.shields.io/badge/GitHub%20CLI-repo%20workflow-181717?style=plastic&logo=github&logoColor=white&labelColor=2d333b)
![pytest](https://img.shields.io/badge/pytest-tests-0A9EDC?style=plastic&logo=pytest&logoColor=white&labelColor=2d333b)
![pytest-cov](https://img.shields.io/badge/pytest--cov-coverage-0A9EDC?style=plastic&logo=pytest&logoColor=white&labelColor=2d333b)
![Vitest](https://img.shields.io/badge/Vitest-tests-6E9F18?style=plastic&logo=vitest&logoColor=white&labelColor=2d333b)
![Testing Library](https://img.shields.io/badge/Testing%20Library-components-E33332?style=plastic&logo=testinglibrary&logoColor=white&labelColor=2d333b)
![ESLint](https://img.shields.io/badge/ESLint-lint-4B32C3?style=plastic&logo=eslint&logoColor=white&labelColor=2d333b)  
![Playwright](https://img.shields.io/badge/Playwright-browser%20smoke-2EAD33?style=plastic&logo=playwright&logoColor=white&labelColor=2d333b)
![Prometheus](https://img.shields.io/badge/Prometheus-metrics-E6522C?style=plastic&logo=prometheus&logoColor=white&labelColor=2d333b)
![pypdf](https://img.shields.io/badge/pypdf-PDF%20text-3776AB?style=plastic&labelColor=2d333b)
![ReportLab](https://img.shields.io/badge/ReportLab-synthetic%20PDFs-3776AB?style=plastic&labelColor=2d333b)
![boto3](https://img.shields.io/badge/boto3-AWS%20SDK-FF9900?style=plastic&logo=amazonwebservices&logoColor=white&labelColor=2d333b)
![Render](https://img.shields.io/badge/Render-blueprint-46E3B7?style=plastic&logo=render&logoColor=white&labelColor=2d333b)

The default demo runs the offline engine and needs no LLM key. LLM provider packages are optional and live in `backend/requirements-llm.txt`.

---

## Evaluation results

Results from `backend/scripts/run_eval.py` on the bundled labeled synthetic
dataset. Full report: [docs/EVALUATION.md](docs/EVALUATION.md) and raw JSON:
[docs/eval_results.json](docs/eval_results.json).

**Dataset:** 8 synthetic PDFs (4 base protocols and 4 amendments, 7 pages each),
12 synthetic patients, 224 extracted rules, and hand labels for rules, pages,
structured checks, visits, and amendment changes.

| Metric | Result | Target | Status |
| --- | --- | --- | --- |
| Eligibility extraction accuracy | **100.0%** (F1 100.0%, 92 true positives) | 90% or higher | Pass |
| Citation accuracy | **100.0%** (224 of 224 rules match label page and quote) | 95% or higher | Pass |
| Visit schedule accuracy | **100.0%** (all 48 visits match) | 90% or higher | Pass |
| Amendment change detection F1 | **100.0%** (exact set match 100.0%, 30 true positives) | 90% or higher | Pass |
| Amendment changes found | HT-301: 8, HT-402: 7, HT-501: 7, HT-601: 8 | Labeled counts | Pass |
| Test pass rate | **100.0%** (83 of 83 executed tests) | 100% | Pass |
| Test coverage (backend) | **94.3%** | 80% or higher | Pass |
| Median document latency | **85.9 ms** per document | Under 3000 ms | Pass |
| P95 document latency | **208.9 ms** | Tracked | Info |
| Cost per document | **$0.0000** (0 tokens, offline mode) | $0.00 offline | Info |

**Tests:** 83 of 83 executed tests passed: 61 backend tests (2 PostgreSQL-only
tests are skipped on SQLite and run in the Postgres CI job) and 22 frontend
Vitest tests. Coverage is measured on the backend Python app by pytest-cov.

**What these numbers mean:** This is a small, clean synthetic benchmark. It
shows the parser, citation checks, screening, amendment matcher, and test suite
work as designed. Real sponsor protocols vary much more, so real-world accuracy
would be lower without more tuning and validation. These results are not a
clinical claim. See [docs/QA_REPORT.md](docs/QA_REPORT.md) for QA findings and
fixes.

---

## Observability and compliance

- **Structured JSON logs:** one log line per request and pipeline step with a
  request ID and latency.
- **Prometheus metrics:** `/metrics` returns Prometheus text. `/api/metrics`
  returns app metrics plus the latest evaluation report.
- **Stage metrics:** latency, tokens in, tokens out, and cost in USD are stored
  per stage in `metric_events` and `llm_calls`. Offline mode records $0.00.
- **Citation gate:** every rule, answer, and agent claim carries a page number
  and quote. A missing or wrong citation blocks compliance approval.
- **Human review gate:** confidence below 0.75, a rule without a machine check,
  or an uncertain screening result forces `needs_review` and creates a review
  item. Low-confidence items cannot be auto-approved.
- **Audit trail:** append-only events for uploads, extraction, agent runs,
  checklist changes, screenings, reviews, amendments, answers, and exports. The
  UI can export the audit trail as JSON.
- **Test and accuracy gates in CI:** accuracy must stay at or above 95%, and
  tests, lint, build, Postgres checks, and browser smoke must pass.

See [docs/COMPLIANCE.md](docs/COMPLIANCE.md) for the full control list.

---

## Run locally

**Prerequisites:** Python 3.12, Node.js 22 (with npm), and Git. Docker is
optional. All data is synthetic. Do not create or commit `.env` or
`.env.example` files: settings come from runtime environment variables only.

### 1. Backend API

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- API health: http://localhost:8000/health
- Interactive API docs: http://localhost:8000/docs
- Default database: SQLite under `backend/storage/`. The four synthetic demo
  protocols are seeded at startup (`AUTO_SEED=true`).
- To use PostgreSQL with pgvector, set `DATABASE_URL` as an environment
  variable (see [Configuration](#configuration)).

Run backend tests and the evaluation:

```powershell
cd backend
pytest -q
python scripts/run_eval.py
```

`run_eval.py` runs the labeled accuracy checks, pytest with coverage, the
frontend Vitest suite, and rewrites `docs/EVALUATION.md`,
`docs/eval_results.json`, and `backend/data/eval/latest.json`.

### 2. Frontend

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000. The frontend reads the API from
`NEXT_PUBLIC_API_BASE` (default `http://localhost:8000`). Set it in your shell
if your API runs on another host. No env file is needed.

Checks:

```powershell
cd frontend
npm run lint
npm test
npm run build
```

`npm run build` creates a static export in `frontend/out`. To match GitHub
Pages, set `NEXT_PUBLIC_BASE_PATH=/Protocol-Pilot` during the build.

### 3. Full stack with Docker Compose (optional)

```powershell
docker compose up --build
```

- Frontend (nginx): http://localhost:3000
- API: http://localhost:8000
- PostgreSQL 16 with pgvector: localhost:5432
- Redis 7: localhost:6379

The compose file starts PostgreSQL, Redis, the API, the event log worker, and
the frontend. It is a reference local stack; Docker must be running.

### 4. Browser smoke test (optional)

The browser smoke test expects the API on port 8000 and the static frontend on
port 3000. It signs in through the demo session card, switches to the reviewer
role for the review step, and checks the offline snapshot fallback:

```powershell
python demo/ui_smoke.py
```

---

## Configuration

Set these environment variables in your shell or hosting dashboard. Never put
real values in the repo. There are no `.env` files in this project.

| Variable | Used by | What it does | Default |
| --- | --- | --- | --- |
| `DATABASE_URL` | Backend | PostgreSQL URL (`postgresql+psycopg://...`). If unset, uses SQLite. | SQLite file in `backend/storage/` |
| `REDIS_URL` | Backend | Redis URL for the audit and request event queue. If unset, events are logged inline. | unset |
| `STORAGE_DIR` | Backend | Folder for uploaded PDFs when S3 is not set. | `./storage` |
| `EVAL_REPORT_PATH` | Backend | Path to the evaluation JSON shown by the API. | `docs/eval_results.json` |
| `CORS_ORIGINS` | Backend | Comma-separated allowed frontend origins. | `http://localhost:3000,http://127.0.0.1:3000,https://fetachino.github.io` |
| `RATE_LIMIT_PER_MINUTE` | Backend | Maximum API requests per client IP in one minute. | `240` |
| `AUTH_TOKEN_HOURS` | Backend | Lifetime of a signed demo session token in hours. | `12` |
| `AUTO_SEED` | Backend | Seed the four synthetic demo protocols at startup. | `true` |
| `LOW_CONFIDENCE_THRESHOLD` | Backend | Confidence below this value needs human review. | `0.75` |
| `UPLOAD_MAX_MB` | Backend | Maximum PDF upload size in MB. | `20` |
| `TESSERACT_CMD` | Backend | Path to the Tesseract OCR program when it is not on `PATH`. | auto-detected |
| `AWS_S3_BUCKET` | Backend | Enables the S3 storage adapter when set. | unset |
| `AWS_REGION` | Backend | AWS region for S3 and Bedrock. | `us-east-1` |
| `LLM_PROVIDER` | Backend | `offline` (default), `openai`, `azure_openai`, `anthropic`, or `bedrock`. | `offline` |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | Backend | Optional OpenAI provider settings. | unset / `gpt-4o-mini` |
| `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT`, `AZURE_OPENAI_API_VERSION` | Backend | Optional Azure OpenAI provider settings. | unset |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Backend | Optional Anthropic provider settings. | unset |
| `BEDROCK_MODEL_ID` | Backend | Optional Bedrock model id. Credentials come from the normal AWS SDK chain. | `anthropic.claude-3-haiku-20240307-v1:0` |
| `NEXT_PUBLIC_API_BASE` | Frontend | Public backend URL the browser calls. | `http://localhost:8000` |
| `NEXT_PUBLIC_BASE_PATH` | Frontend build | Sub-path for static hosting. Use `/Protocol-Pilot` for GitHub Pages. | empty |

LLM provider packages are optional and live in
`backend/requirements-llm.txt`. The offline engine is the default so anyone can
reproduce the evaluation with no keys and $0.00 cost.

---

## Deployment

### What is live now

- **Frontend:** built and deployed to GitHub Pages by
  `.github/workflows/pages.yml`. The build uses the repository variable
  `NEXT_PUBLIC_API_BASE` for the backend URL.
- **Backend:** FastAPI on a Render free web service at
  `https://protocolpilot-api.onrender.com`.
- **Database:** Neon free PostgreSQL with pgvector. Render reads its connection
  string from the `DATABASE_URL` environment variable set in the Render
  dashboard; no secret is stored in this repo.
- **Queue:** Render Key Value free instance (Redis-compatible) for event logs.

The Render web service sleeps after idle time, so the first request can take
about 50 seconds. The Pages site shows a read-only snapshot while the API is
waking up or unreachable. It keeps retrying in the background, checks again
when the tab comes back online or visible, and loads live data again as soon as
the API answers. Writes stay disabled until then.

### Backend hosting setup

The repo includes a Render Blueprint at `render.yaml` with the FastAPI API and
Render Key Value. The frontend stays on GitHub Pages. To recreate or move it:

1. Create a new Render Blueprint from this repo on Render.
2. Create a Neon free project and copy its PostgreSQL connection string.
3. Set `DATABASE_URL` to that connection string in the Render API service
   environment variables. The API creates the `vector` extension and tables on
   start, then seeds the synthetic demo data.
4. After the API gets its public URL, set the GitHub repository variable
   `gh variable set NEXT_PUBLIC_API_BASE --body "https://your-api.example.com"`.
5. Rerun the Pages workflow `gh workflow run pages.yml --ref main`.
6. Keep `CORS_ORIGINS` set to `https://fetachino.github.io` on the API service.

### Other deployment references

- `docker-compose.yml`: local full stack with pgvector, Redis, API, worker, and
  nginx frontend.
- `infra/k8s/protocolpilot.yaml`: Kubernetes namespace, config map, API, worker,
  frontend, services, and ingress.
- `infra/aws/`: S3 bucket policy, ECS Fargate task definition, IAM task role,
  CloudWatch alarms, and a Lambda event logger.
- `infra/databricks/`: CSV analytics export and Unity Catalog PySpark loader.
- `infra/README.md` explains how these pieces fit together.

These cloud and cluster files are deployment references and contain no secrets.

---

## Limitations

- **Synthetic data only.** No real patient data, no PHI, and no clinical use.
  ProtocolPilot is not a medical device and does not make clinical decisions.
- **Small labeled benchmark.** 8 synthetic PDFs and 12 synthetic patients. The
  100% scores show the pipeline works as designed on clean synthetic layouts;
  real protocols will be much harder and will need broader validation.
- **Deterministic offline extractor.** The default engine uses clear section
  headings and patterns for common rule wording. It handles several numbered and
  unnumbered heading styles, marker variants, and OCR pages, but unusual sponsor
  layouts still need layout tuning and LLM extraction checks. Free-text judgment
  rules are marked low confidence and sent to human review.
- **Demo login, not production identity.** The demo has two synthetic accounts
  (Study Coordinator and Principal Reviewer) with signed tokens, role checks, and
  per-IP rate limits. There is no SSO, MFA, or user database. Rate limits live in
  memory per API process, so multiple replicas need shared limits. A production
  deployment should add an identity provider and shared rate limiting.
- **Free hosting cold starts.** The Render free web service sleeps after idle
  time, so the first request can take about 50 seconds. Neon free Postgres also
  wakes from idle. The frontend shows a read-only snapshot while the API is
  unavailable, retries in the background, and loads live data again when the API
  answers. It never pretends a write succeeded.
- **LLM providers are wired but off by default.** The default demo uses the
  deterministic offline extractor and template messages, so tokens are 0 and cost
  is $0.00. All four provider adapters are covered by mocked tests. Real provider
  calls need your own API keys, and their cost and latency will differ.
- **Uploads run inside the request.** PDF extraction and screening happen in the
  API request, with a 20 MB limit. The Redis worker handles event logs, not a
  bulk background ingestion queue.
- **Reference infrastructure.** Docker Compose validates with
  `docker compose config`; the live API and queue run on Render free services
  with Neon free Postgres. Kubernetes, AWS, and Databricks files are included as
  working reference assets and were not deployed to paid cloud accounts.
- **Browser support:** automated smoke tests run in Chrome (Chromium); Safari and
  Firefox were not tested in CI.

---

## Documentation map

| Doc | What is inside |
| --- | --- |
| [docs/PRD.md](docs/PRD.md) | Problem, users, goals, stories, acceptance criteria, ticket board, risks |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Components, data model, flows, agent workflow, deployment shape, ADRs |
| [docs/API.md](docs/API.md) | Endpoints, payloads, errors, examples |
| [docs/AGENT_LOG.md](docs/AGENT_LOG.md) | Real agent messages, disagreement, fix, review flags, GitHub PR history |
| [docs/EVALUATION.md](docs/EVALUATION.md) | Accuracy, citations, visits, amendments, tests, coverage, latency, cost |
| [docs/COMPLIANCE.md](docs/COMPLIANCE.md) | Citation gate, human review, audit events, control checklist |
| [docs/QA_REPORT.md](docs/QA_REPORT.md) | Test suites, smoke steps, findings, fixes, known limits |
| [docs/MCP.md](docs/MCP.md) | MCP tool server, tools, client config, demo command |
| [docs/architecture.svg](docs/architecture.svg) | Rendered architecture diagram |
| [infra/README.md](infra/README.md) | Docker, Kubernetes, AWS, Databricks, and Render notes |
| [LICENSE](LICENSE) | MIT license |

---

All data is synthetic. No real patient data.
