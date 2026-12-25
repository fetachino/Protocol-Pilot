# ProtocolPilot Architecture

- Owner: Architect Agent
- Status: Approved for build
- Version: 1.0
- Related tickets: PROTO-102 (#2), PROTO-107 (#7), PROTO-110 (#10)

## 1. Design goals

1. Keep the system easy to run and easy to review.
2. Make every factual output traceable to a protocol page and a short quote.
3. Keep the agent workflow visible through small structured messages.
4. Work without paid API keys, then allow LLM providers when keys are set.
5. Use PostgreSQL with pgvector in production and SQLite for quick local tests.
6. Never block on one cloud vendor. The same code runs in Docker, Kubernetes,
   AWS, Render, or a laptop.

## 2. System context

A rendered version of this map lives in `docs/architecture.svg`.

```mermaid
flowchart LR
    U[User browser] --> FE[Next.js + React + TypeScript]
    FE -->|HTTPS JSON and file upload| API[FastAPI backend]
    API --> ORCH[LangGraph agent orchestrator]
    API --> ING[PDF ingestion and extraction]
    API --> RAG[RAG retrieval]
    API --> RULES[Screening and amendment engine]
    API --> AUDIT[Audit and metrics]
    ORCH --> LLM[LLM adapters: OpenAI, Azure OpenAI, Anthropic, Bedrock, offline]
    ING --> STORE[(Object store: local disk or AWS S3)]
    ING --> DB[(PostgreSQL + pgvector)]
    RAG --> DB
    RULES --> DB
    AUDIT --> DB
    API --> Q[(Redis event queue)]
    Q --> WORKER[Event log worker]
    WORKER --> LOGS[CloudWatch or stdout JSON logs]
    API --> LOGS
    API --> PROM[Prometheus /metrics]
    DB -. optional export .-> UC[Databricks Unity Catalog]
```

## 3. Main components

### 3.1 Frontend

- Next.js App Router with React and TypeScript.
- Static export mode for GitHub Pages, plus normal server mode for Docker.
- One dashboard page, one protocol workspace with tabs, one agents page, and
  one about page.
- The UI calls the FastAPI backend with `NEXT_PUBLIC_API_BASE`.
- A demo session card starts a Coordinator session and lets the user switch to
  the Reviewer role. The bearer token is stored in browser storage.
- If the public demo API is asleep, the UI shows a clear banner and keeps the
  bundled snapshot visible. It retries the health check with growing pauses,
  checks again when the tab comes back online or visible, and loads live data
  again as soon as the API answers. It never pretends to be live.

### 3.2 Backend API

- FastAPI app with routers for protocols, patients and screening, reviews,
  amendments, agents, audit, metrics, and evaluation.
- Pydantic schemas define every request and response.
- A request ID middleware adds a request ID, measures latency, writes one
  structured JSON log line per request, and enforces a per-client sliding
  window rate limit (`RATE_LIMIT_PER_MINUTE`).
- Demo auth signs short-lived tokens with a per-process key and checks roles on
  write routes. Read routes stay public.
- CORS allows the deployed frontend and local dev origins.
- Uploads are limited by size, must start with the PDF magic bytes, and are
  stored under random names so a user cannot pick a file path.

### 3.3 Storage layer

| Data | Local default | Production option |
| --- | --- | --- |
| Relational data | SQLite file in `backend/storage` | PostgreSQL 16 |
| Vector embeddings | JSON array in SQLite | pgvector `vector(384)` column |
| Uploaded PDFs | `backend/storage/uploads` | AWS S3 bucket |
| Queue | Inline in the API process | Redis list of audit and request events consumed by the event worker (`python -m app.worker`). Uploads always run inside the API request and return errors directly to the user. |
| Logs and metrics | stdout JSON and Prometheus text | CloudWatch Logs and Metrics |

The SQLAlchemy models use PostgreSQL when `DATABASE_URL` starts with
`postgresql`. On first connect the app runs `CREATE EXTENSION IF NOT EXISTS
vector` and creates a `vector(384)` embedding column. Queries use pgvector
cosine distance for candidate chunks, then a small lexical re-rank. On SQLite
the same cosine math and re-rank run in Python so tests stay fast.

### 3.4 Document ingestion and extraction

1. Read the PDF with pypdf and keep text for each page. If a page has no text
   layer, render it with pypdfium2 and read it with Tesseract OCR. The version
   metadata and extraction audit row keep `ocr_pages`.
2. Clean each page into lines and find numbered or unnumbered section headings.
   Known section titles work with `1. TITLE`, `Section 1: Title`,
   `1. Title`, and plain title-case forms.
3. Extract rules by section:
   - Endpoints: `Primary endpoint:` or `Primary objective:` markers with
     colon or dash separators.
   - Eligibility: `I1.` / `I1:` / `I1-` items or `Inclusion criterion 1:`
     and `Exclusion criterion 1:` items.
   - Visits: `Visit N - Name (Day window): assessments` lines, including
     wrapped assessment lines.
   - Safety: `Safety rule N:` or `Safety Rule #N -` lines.
   - Data rules: `Data rule N:` or `Data Rule #N -` lines. A combined safety
     and data section extracts both types.
4. Join wrapped lines until the next item or section heading.
5. Parse common structured checks for eligibility, such as age, HbA1c, eGFR,
   BMI, diagnosis, and yes/no history fields.
6. Set a confidence score. Clear structured rules score high. Free-text
   judgment rules score low and need human review.
7. Store each rule with its page number, quote, section, and confidence.
8. Chunk each page with LangChain `RecursiveCharacterTextSplitter`, embed the
   chunks, and store them in the vector table.

Extraction is deterministic by default. LLM provider adapters are included and
tested with mocked clients, but the offline demo makes no provider calls. Any
future LLM output must still pass the citation gate before use.

### 3.5 RAG answers

1. Embed the user question with the same hashing embedder.
2. Fetch candidate chunks with pgvector cosine distance, or Python cosine on
   SQLite.
3. Re-rank candidates with a mix of vector score and keyword overlap.
4. Pick the best sentence from the top chunks.
5. Return an answer with citations, or say that no clear answer was found.
6. Log every answer and its citations to the audit table.

No uncited protocol claim is returned as an answer.

### 3.6 Screening engine

- The rule evaluator compares synthetic patient fields with a rule's
  structured check.
- Inclusion rules pass when the check is true. Exclusion rules pass when the
  disqualifying condition is false.
- A rule without a structured check returns `uncertain`.
- If any rule fails, the patient is `ineligible`.
- Else if any rule is uncertain, the patient is `needs_review`.
- Else the patient is `eligible`.
- Low confidence rules and uncertain screenings create open review items.
- Reviewers accept or reject each item. Decisions are stored and audited.

### 3.7 Amendment engine

1. Store the amended PDF as a new version and extract its rules.
2. Compare each rule type separately against the previous active version.
3. First match identical normalized text. Then match by structured field or
   visit name, then by best text similarity above a threshold.
4. Paired rules with differences become `changed`, listing changed fields.
5. Unmatched new rules are `added`; unmatched old rules are `removed`.
6. Write an amendment record, change rows, and audit events.
7. Move the active version to the new version. Old versions stay available.

### 3.8 Checklist generator

The generator turns extracted rules into site tasks:

- One task for each visit, owned by the site coordinator.
- One task for each safety rule, owned by the safety lead or investigator.
- One task for each data rule, owned by the data manager.
- One eligibility confirmation task, owned by the study coordinator.

Each task has a title, owner role, timing, priority, source rule code, page,
and quote. Checking a task off writes an audit event.

### 3.9 Observability

- One JSON log line per request and per pipeline step.
- Metric rows for each stage: latency, tokens in, tokens out, cost in USD.
- Token cost is $0.00 when the offline engine runs. Provider calls use a small
  price table and record real usage from the provider response.
- `/api/metrics` returns app metrics plus the latest evaluation report.
- `/metrics` returns Prometheus text for scraping.
- Evaluation results include accuracy, citation coverage, test pass rate,
  coverage, latency, and cost per document.

## 4. Agent workflow

### 4.1 Agents and roles

| Agent | Role | Main output |
| --- | --- | --- |
| Product Manager | Reads Jira-style tickets and protocol context | User stories, acceptance criteria, priorities |
| Architect | Turns stories into design choices | API map, data model, workflow decisions |
| Backend Developer | Reports ingestion, RAG, extraction, and fixes | Data contract and fix notes |
| Frontend Developer | Maps data to screens and review flows | Screen plan and handoff |
| QA Tester | Checks extraction, citations, and tests | Review findings and merge gate |
| Compliance and Audit | Checks citations and logs decisions | Approval with conditions or flags |

### 4.2 LangGraph flow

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

The graph state holds the protocol, version, extracted rules, citation checks,
QA findings, fix notes, and the list of messages. Every agent node appends one
or more `AgentMessage` records.

### 4.3 Structured message contract

Every message has the same fields:

| Field | Type | Meaning |
| --- | --- | --- |
| run_id | string | Ties messages to one agent run |
| seq | number | Order in the run |
| from_agent | string | Sender key, such as `qa_tester` |
| to_agent | string | Receiver key or `all` |
| kind | enum | `proposal`, `decision`, `handoff`, `review`, `disagreement`, `fix`, `flag`, `approval`, `log` |
| subject | string | Short headline |
| body | string | Simple English message |
| structured | object | Machine-readable payload |
| citations | array | Page citations used by the message |
| confidence | number | 0 to 1 |

Messages are stored in the database, shown in the app, and exported to
`docs/AGENT_LOG.md` by a script.

### 4.4 How the agents disagree and fix issues

- QA checks every rule for a page and a quote on that page.
- If a rule lacks a machine check or has low confidence, QA raises a
  disagreement and blocks automatic approval.
- The Backend Developer applies a fix: the screening gate marks any uncertain
  result as `needs_review`.
- QA re-checks the fix and approves.
- Compliance logs the decision and approves with conditions: a named human
  reviewer must resolve open items.

The app shows this thread, including the disagreement and the fix, in the
Agents tab. The same thread is written to `docs/AGENT_LOG.md`.

## 5. Data model

```mermaid
erDiagram
    PROTOCOLS ||--o{ PROTOCOL_VERSIONS : has
    PROTOCOL_VERSIONS ||--o{ RULES : contains
    PROTOCOL_VERSIONS ||--o{ CHUNKS : indexes
    PROTOCOL_VERSIONS ||--o{ CHECKLIST_ITEMS : generates
    PROTOCOL_VERSIONS ||--o{ SCREENINGS : evaluates
    PROTOCOLS ||--o{ SCREENINGS : has
    PATIENTS ||--o{ SCREENINGS : receives
    PROTOCOLS ||--o{ REVIEW_ITEMS : flags
    PROTOCOLS ||--o{ AMENDMENTS : tracks
    AMENDMENTS ||--o{ CHANGES : lists
    PROTOCOLS ||--o{ AGENT_RUNS : runs
    AGENT_RUNS ||--o{ AGENT_MESSAGES : contains
    PROTOCOLS ||--o{ AUDIT_EVENTS : logs
    PROTOCOLS ||--o{ METRIC_EVENTS : measures
```

Key tables:

| Table | Purpose |
| --- | --- |
| protocols | One row per trial protocol |
| protocol_versions | Base PDF and each amendment PDF |
| rules | Cited eligibility, visit, endpoint, safety, and data rules |
| chunks | Page chunks and embeddings for RAG |
| checklist_items | Site tasks with owners, timing, and citations |
| patients | Synthetic patient records |
| screenings | Result and per-rule checks for one patient and version |
| review_items | Human review queue for low confidence items |
| amendments | One amendment comparison |
| changes | Added, removed, and changed rules in an amendment |
| agent_runs | One run of the six-agent graph |
| agent_messages | Structured messages in a run |
| audit_events | Append-only log of decisions and actions |
| metric_events | Stage latency, tokens, and cost |
| llm_calls | Provider call usage and cost when an LLM is used |

Indexes cover protocol and version keys, rule type, review status, audit time,
and agent run order. The chunks table has a pgvector HNSW index on PostgreSQL.

## 6. Tech stack and tools

ProtocolPilot uses this stack, which matches the target role profile:

| Layer | Stack | How it is used here |
| --- | --- | --- |
| Languages | **Python** main language, plus SQL. Java, Scala, R are plus skills. | All backend logic, tests, evaluation, and SQL queries are in Python and SQL. Java, Scala, and R are listed as bonus skills and are not required to run the app. |
| Frontend | **React and TypeScript** | Next.js App Router with typed API clients and components. |
| Backend | **FastAPI** | REST API, upload handling, validation, and OpenAPI docs. |
| Agents and RAG | **LangGraph and LangChain** | LangGraph runs the six-agent graph. LangChain splits text, and the vector store uses pgvector. |
| Cloud | **AWS** cloud, S3, Lambda, ECS, IAM, CloudWatch | Optional S3 storage adapter, Lambda queue handler, ECS service plan, least-privilege IAM policy, and CloudWatch log and metric plan. |
| Data platform | **Databricks and Unity Catalog** | Optional export job writes evaluation and rule tables to Unity Catalog tables for analytics. |
| Data and delivery | **PostgreSQL**, Docker, Kubernetes, GitHub Actions CI/CD | pgvector database, Dockerfiles and Compose, Kubernetes manifests, and CI plus Pages deploy workflows. |
| LLM APIs | OpenAI, Azure OpenAI, Anthropic, Bedrock | One provider adapter with offline default and optional keys from env vars. |

Additional tools: Redis for the event queue, pypdf for PDF text, reportlab for the
synthetic PDFs, pytest and pytest-cov for tests, Playwright with Chrome for
browser checks and demo recording, edge-tts for narration, and ffmpeg for video.

## 7. Deployment topology

### 7.1 Live demo setup

- Frontend: Next.js static export deployed to GitHub Pages by GitHub Actions.
- Backend: FastAPI on a Render free web service at
  `https://protocolpilot-api.onrender.com`, with a Render Key Value instance for
  the event queue.
- Database: Neon free PostgreSQL with pgvector. The connection string is set as
  `DATABASE_URL` in the Render dashboard and is not stored in the repo.
- Demo data is seeded at startup from the labeled synthetic PDFs.
- The frontend uses `NEXT_PUBLIC_API_BASE` to find the backend.

### 7.2 Durable cloud options

- **Render**: `render.yaml` blueprint defines the API web service and Key Value
  instance; PostgreSQL with pgvector runs on Neon free.
- **AWS**: S3 for PDFs behind an IAM role, ECS Fargate for the API and the
  event log worker, RDS PostgreSQL with pgvector, ElastiCache Redis, CloudWatch
  logs and alarms, and Lambda for queued event log handling. The reference
  manifest lives in `infra/aws/`.
- **Kubernetes**: manifests in `infra/k8s/` run the API, event log worker, and
  frontend with readiness and liveness probes.
- **Local**: Docker Compose starts PostgreSQL with pgvector, Redis, the API,
  the event log worker, and the frontend.

## 8. Security and trust

- Demo auth uses two synthetic accounts, signed bearer tokens, and role checks
  on write routes. A real deployment must add SSO, MFA, and per-site data
  limits.
- Rate limits apply per client IP in each API process. Multi-replica hosting
  needs a shared limiter (for example Redis).
- No real patient data. The UI and PDFs carry a synthetic data banner.
- Uploads are checked for type, size, and PDF header. File names are random.
- API errors do not leak stack traces. Logs keep request IDs.
- CORS is limited to the configured frontend origins.
- Secrets are read from runtime env vars. No `.env` file is committed. The CI
  hygiene job blocks env files and secret-like strings.
- Compliance gates: no rule without a citation, no auto-approval for low
  confidence items, and every human decision is logged.

## 9. Failure modes and fallbacks

| Failure | Behavior |
| --- | --- |
| No DATABASE_URL | Use SQLite under `backend/storage` |
| No REDIS_URL | Audit events are logged inline in the API process. Uploads always run inline in the API request. |
| No LLM key | Use the offline deterministic extractor and template messages |
| PDF has no text layer | Run Tesseract OCR on textless pages. If OCR is missing or still returns no text, return 422 with a clear message |
| Backend offline in UI | Show banner and bundled snapshot; disable writes; keep retrying until the API answers |
| Free API sleeps or API host changes | Pages shows the read-only snapshot and retries; update `NEXT_PUBLIC_API_BASE` and rebuild frontend if the API URL changes |
| LLM call fails | Log the error, keep the deterministic result, mark provider unused |

## 10. Architecture decisions

| ID | Decision | Reason |
| --- | --- | --- |
| ADR-001 | Deterministic extraction first, LLM optional | Works offline, is fast, and gives repeatable tests |
| ADR-002 | Store rules per version | Needed for clean amendment diffs |
| ADR-003 | pgvector in Postgres, Python cosine on SQLite | Production vector search with easy local tests |
| ADR-004 | Run uploads inline in the API and use a Redis list for audit events with a worker logger | Upload errors reach the user right away, and the event queue still shows how a worker fits in production |
| ADR-005 | Static export frontend on GitHub Pages | Free public link with no server to keep awake |
| ADR-006 | Every protocol fact must carry a citation | Auditability and compliance |
| ADR-007 | Uncertain screening goes to a named human reviewer | Safety over automation |
| ADR-008 | Structured message contract for agents | Messages are testable, storable, and easy to show |
