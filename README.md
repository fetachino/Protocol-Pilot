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

## Live links

| What | Link |
| --- | --- |
| **Live app** (GitHub Pages) | https://fetachino.github.io/Protocol-Pilot/ |
| **Narrated demo video** (93 seconds, MP4 with sound) | https://fetachino.github.io/Protocol-Pilot/demo/protocolpilot-demo.mp4 |
| Demo video in the repo | [`frontend/public/demo/protocolpilot-demo.mp4`](frontend/public/demo/protocolpilot-demo.mp4) |
| **Public backend API** (temporary tunnel) | https://strong-birthday-hire-mae.trycloudflare.com/health |
| API interactive docs | https://strong-birthday-hire-mae.trycloudflare.com/docs |
| Example protocol workspace | https://fetachino.github.io/Protocol-Pilot/protocols/1/ |
| Field guide (about, metrics, stack) | https://fetachino.github.io/Protocol-Pilot/about/ |
| **GitHub repo** | https://github.com/fetachino/Protocol-Pilot |

The frontend is hosted on GitHub Pages and stays up. The public backend runs on
a temporary Cloudflare quick tunnel from the demo machine, so it may expire.
When the backend is unreachable, the UI shows a clear read-only snapshot banner
and never pretends a write was saved. See [Deployment](#deployment) for how to
point the site at a permanent API with the included `render.yaml` blueprint.

---

## What it does

1. **Upload a synthetic protocol PDF.** The pipeline reads every page, extracts
   rules with page numbers and short quotes, chunks pages for RAG, and runs the
   six-agent huddle.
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
7. **Ask cited questions.** Answers come with page citations, or an honest "no
   clear answer found" reply. Uncited protocol claims are never returned.
8. **Inspect the audit trail and metrics.** Every upload, extraction, agent
   decision, checklist update, review, answer, and amendment is logged. The
   audit trail exports as JSON. Logs, latency, token cost, accuracy, and test
   coverage are visible in the app and in `/metrics`.

---

## Demo video

[![ProtocolPilot demo video preview](demo/screenshots/09-demo-video.png)](https://fetachino.github.io/Protocol-Pilot/demo/protocolpilot-demo.mp4)

**[Watch or download the narrated demo video (MP4, 93 seconds)](https://fetachino.github.io/Protocol-Pilot/demo/protocolpilot-demo.mp4)**

- Recorded on the live GitHub Pages app with the live backend.
- Upbeat, clear voice (`en-US-EmmaNeural`) with simple English narration.
- A warm clay ring pulses around the cursor on every click.
- Covers problem, upload, agents working, checklist, patient screening,
  amendment change, audit trail, and evaluation metrics.
- Under two minutes: 93.3 seconds, 1440 x 900 H.264 with AAC stereo sound.
- The script is reproducible with `demo/narrate.py`, `demo/record_demo.py`, and
  `demo/compose_demo.py`. Narration text lives in `demo/narration.json`.

The video also plays on the app's [Field guide page](https://fetachino.github.io/Protocol-Pilot/about/#demo).

---

## Screenshots

All screenshots come from the live GitHub Pages app with the live API connected.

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

**Flow in simple words:**

1. **Browser:** Next.js static export with React and TypeScript, hosted on
   GitHub Pages. It talks to the FastAPI backend over HTTPS JSON and file upload.
2. **FastAPI:** One upload endpoint reads the PDF, extracts cited rules, builds
   the checklist, indexes page chunks, and starts the agent huddle. Uploads run
   inline in the API request so errors reach the user right away.
3. **Extraction and RAG:** pypdf reads page text. Rules are parsed by section
   with page number, quote, and confidence. LangChain splitter chunks pages and
   embeddings go to PostgreSQL with pgvector (SQLite cosine locally).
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

See the real messages, disagreements, fixes, and review flags in the app's
**Agents** tab and in [docs/AGENT_LOG.md](docs/AGENT_LOG.md).

---

## Agent roles

| Agent | Branch | What it does in ProtocolPilot |
| --- | --- | --- |
| **Product Manager Agent** | `agent/product-manager` | Reads Jira-style GitHub Issues and writes the PRD, user stories, acceptance criteria, and priorities. |
| **Architect Agent** | `agent/architect` | Designs the API, database, agent workflow, system diagram, deployment shape, and README. |
| **Backend Developer Agent** | `agent/backend` | Builds PDF ingestion, RAG, extraction, screening, amendment diff, APIs, and agent graph. |
| **Frontend Developer Agent** | `agent/frontend` | Builds the custom brand, dashboard, protocol workspace, review flow, and field guide. |
| **QA Tester Agent** | `agent/qa` | Writes and runs tests, builds the labeled evaluation, checks accuracy, and blocks bad merges. |
| **Compliance and Audit Agent** | `agent/compliance` | Checks every rule and answer has a citation, logs decisions, and flags low-confidence items for human review. |

The agent team talks with structured messages. Their complete conversation and
the real GitHub review trail are in [docs/AGENT_LOG.md](docs/AGENT_LOG.md).

---

## GitHub process

The repo shows the build process step by step:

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

## Tech stack and tools used

### Core stack ("About" in the app)

| Area | Stack used here |
| --- | --- |
| **Languages** | **Python** is the main language, plus **SQL**. **Java, Scala, and R** are listed as plus skills on the role; this build keeps the core in Python and SQL. |
| **Frontend** | **React and TypeScript** with Next.js App Router, strict TypeScript, and a hand-written CSS design system. |
| **Backend** | **FastAPI** with Pydantic v2 schemas, automatic OpenAPI docs, request IDs, and clear error codes. |
| **Agents and RAG** | **LangGraph and LangChain**: LangGraph runs the six-agent StateGraph; LangChain text splitters chunk protocol pages; pgvector stores embeddings for vector search. |
| **Cloud** | **AWS** cloud, S3, Lambda, ECS, IAM, CloudWatch: S3 storage adapter, Lambda event logger, ECS Fargate task definition, least-privilege IAM policy, and CloudWatch log and alarm setup in `infra/aws/`. |
| **Data platform** | **Databricks and Unity Catalog**: CSV analytics export plus a PySpark loader for governed Delta tables in `infra/databricks/`. |
| **Data and delivery** | **PostgreSQL** 16 with pgvector, **Docker** and Docker Compose, **Kubernetes** manifests, and **GitHub Actions** CI/CD with GitHub Pages hosting. |
| **LLM APIs** | **OpenAI, Azure OpenAI, Anthropic, and Bedrock** adapters live behind one client with token counting and cost tracking. The default demo uses the offline engine and needs no key. |

### Tools used

GitHub Issues, GitHub Pull Requests, GitHub Actions, GitHub Pages, GitHub CLI,
Render blueprint, Docker, Docker Compose, Kubernetes manifests, pytest,
pytest-cov, Vitest, Testing Library, ESLint, TypeScript, Next.js, Playwright,
Chrome, edge-tts, FFmpeg, Prometheus client, ReportLab, pypdf, SQLAlchemy,
LangGraph, LangChain, pgvector, Redis, boto3, and Unity Catalog.

For the demo video and tunnel, we also used `edge-tts` for the voice, `ffmpeg`
for video assembly, and `cloudflared` for the temporary public backend URL.

### Brand and design

The UI does not use a stock dashboard template. It uses warm paper (`#F4EEE1`),
deep forest ink (`#132019`), moss, clay, amber, signal lime, and teal, with
editorial **Fraunces** headlines, **Bricolage Grotesque** body text, and
**IBM Plex Mono** labels. The logo and favicon are a folded paper plane in a
dashed flight orbit.

---

## Evaluation results

All numbers below come from a real run of
`backend/scripts/run_eval.py` on the bundled labeled synthetic dataset.
Full report: [docs/EVALUATION.md](docs/EVALUATION.md) and raw JSON:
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
| Test pass rate | **100.0%** (63 of 63 executed tests) | 100% | Pass |
| Test coverage (backend) | **92.5%** | 80% or higher | Pass |
| Median document latency | **143.1 ms** per document | Under 3000 ms | Pass |
| P95 document latency | **243.7 ms** | Tracked | Info |
| Cost per document | **$0.0000** (0 tokens, offline mode) | $0.00 offline | Info |

**Tests:** 63 of 63 executed tests passed: 46 backend tests (2 PostgreSQL-only
tests are skipped on SQLite and run in the Postgres CI job) and 17 frontend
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

### 4. Browser smoke test and demo video (optional)

The browser smoke test expects the API on port 8000 and the static frontend on
port 3000:

```powershell
python demo/ui_smoke.py
```

To rebuild the narrated demo video you need Playwright, Chrome, `edge-tts`, and
`ffmpeg`:

```powershell
python demo/narrate.py
python demo/record_demo.py --base https://fetachino.github.io/Protocol-Pilot/ --api https://your-api.example.com
python demo/compose_demo.py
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
| `CORS_ORIGINS` | Backend | Comma-separated allowed frontend origins. | `*` in dev |
| `AUTO_SEED` | Backend | Seed the four synthetic demo protocols at startup. | `true` |
| `LOW_CONFIDENCE_THRESHOLD` | Backend | Confidence below this value needs human review. | `0.75` |
| `UPLOAD_MAX_MB` | Backend | Maximum PDF upload size in MB. | `20` |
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
- **Backend:** FastAPI running in the demo environment behind a temporary
  Cloudflare quick tunnel at
  `https://strong-birthday-hire-mae.trycloudflare.com`.
- **Video:** served from GitHub Pages at
  https://fetachino.github.io/Protocol-Pilot/demo/protocolpilot-demo.mp4 and
  embedded on the Field guide page.

The quick tunnel is not a permanent host. It can expire when the demo machine
stops. The Pages site stays online and shows a clear snapshot fallback banner
for reads; writes are disabled until the API is reachable again.

### Make the backend permanent

The repo includes a Render Blueprint at `render.yaml` with the FastAPI API,
event worker, Redis (`keyvalue`), PostgreSQL 16, and static frontend. To use it:

1. Create a new Render Blueprint from this repo on Render.
2. After the API gets its public URL, set `NEXT_PUBLIC_API_BASE` to that URL for
   the static site (and update `CORS_ORIGINS` to `https://fetachino.github.io`).
3. Update the GitHub repository variable
   `gh variable set NEXT_PUBLIC_API_BASE --body "https://your-api.example.com"`
   and rerun the Pages workflow
   `gh workflow run pages.yml --ref main`.

### Other deployment references

- `docker-compose.yml`: local full stack with pgvector, Redis, API, worker, and
  nginx frontend.
- `infra/k8s/protocolpilot.yaml`: Kubernetes namespace, config map, API, worker,
  frontend, services, and ingress.
- `infra/aws/`: S3 bucket policy, ECS Fargate task definition, IAM task role,
  CloudWatch alarms, and a Lambda event logger.
- `infra/databricks/`: CSV analytics export and Unity Catalog PySpark loader.
- `infra/README.md` explains how these pieces fit together.

These cloud and cluster files are deployment references. They contain no secrets
and were not run against paid cloud accounts for this demo. The live frontend
and backend links above were tested from outside the app.

---

## Limitations

- **Synthetic data only.** No real patient data, no PHI, and no clinical use.
  ProtocolPilot is not a medical device and does not make clinical decisions.
- **Small labeled benchmark.** 8 synthetic PDFs and 12 synthetic patients. The
  100% scores show the pipeline works as designed on clean synthetic layouts;
  real protocols will be much harder and will need broader validation.
- **Offline extractor matches the bundled layout.** Clear headings and
  consistent wording are required. Free-text judgment rules are marked low
  confidence and sent to human review. Real sponsor PDFs need layout tuning and
  LLM extraction checks.
- **No OCR.** Scanned image-only PDFs are rejected with a clear 422 error.
- **No login in the public demo.** A real deployment needs SSO, role-based
  access, rate limits, and tighter CORS.
- **Live backend is temporary.** The public API runs through a quick tunnel, not
  a permanent cloud service. The frontend falls back to a read-only snapshot if
  the API is unreachable and never pretends a write succeeded. Use `render.yaml`
  or your own host for a durable API.
- **LLM providers are wired but off by default.** The default demo uses the
  deterministic offline extractor and template messages, so tokens are 0 and cost
  is $0.00. Provider cost and latency will differ when keys are enabled.
- **Uploads run inline; Redis is an event queue.** The event worker logs audit
  and request events. It is not a full background ingestion queue.
- **Reference infrastructure.** Docker Compose, Kubernetes, AWS, Databricks, and
  the Render blueprint are included as working reference assets, but they were
  not deployed to paid cloud accounts in this demo. The public site uses GitHub
  Pages plus the temporary tunnel.
- **Browser storage and tools:** the demo is tested in Chrome. The UI uses no
  stock dashboard template, and the brand and favicon are custom.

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
| [docs/architecture.svg](docs/architecture.svg) | Rendered architecture diagram |
| [infra/README.md](infra/README.md) | Docker, Kubernetes, AWS, Databricks, and Render notes |
| [demo/screenshots/](demo/screenshots) | Screenshots from the live site |
| [demo/narration.json](demo/narration.json) | Simple English narration text for the video |
| [LICENSE](LICENSE) | MIT license |

---

Built with a six-agent workflow. All data is synthetic. No env files or secrets
in the repo. Made with care for clinical operations teams who need cited,
reviewable work.
