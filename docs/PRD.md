# ProtocolPilot Product Requirements Document

- Owner: Product Manager Agent
- Status: Approved for build
- Version: 1.0
- Last update: 2026-12-23
- Ticket board: GitHub Issues #1 to #10 (Jira-style IDs PROTO-101 to PROTO-110)

## 1. Problem

Clinical trial protocols are long PDF documents. Site teams, data managers, and
clinical operations leads read them by hand to build eligibility checklists,
visit schedules, site tasks, and data rules. This work is slow, hard to audit,
and easy to get wrong. When an amendment arrives, teams must find every changed
rule and update their checklists again. Missed changes cause protocol deviations,
delays, and rework.

## 2. Product summary

ProtocolPilot is a multi-agent web app for clinical trial protocol operations.
A user uploads a synthetic protocol PDF. Six agents work together through
structured messages to turn the PDF into cited, usable operations work:

1. Eligibility rules with page citations.
2. Visit schedules with day windows and assessments.
3. Endpoints, safety rules, and data rules.
4. A site checklist with owners and timing.
5. Synthetic patient screening with a human review queue for uncertain items.
6. Amendment change detection that compares a new PDF with the active version.
7. An audit trail and metrics for latency, cost, citation coverage, and accuracy.

Every factual answer must cite the source page. Low confidence items must go to
a human reviewer and must never be auto-approved.

## 3. Goals

- Cut the time from PDF upload to a cited site checklist to under one minute.
- Make every extracted rule traceable to a page and a short quote.
- Show the agent team's work: proposals, decisions, disagreements, and fixes.
- Detect protocol amendments and explain each added, removed, or changed rule.
- Keep a clear audit trail for every extraction, screening, review, and answer.
- Report real evaluation numbers on a labeled synthetic dataset.
- Use only synthetic data and synthetic patients.

## 4. Non-goals

- This is not a medical device and does not make clinical decisions.
- This does not replace a qualified clinician, monitor, or IRB review.
- This does not validate OCR accuracy for clinical documents. Scanned pages use
  Tesseract, record which pages were read by OCR, and still need human review.
- This does not store real patient data or connect to hospital systems.
- This does not sign legal contracts or submit documents to regulators.

## 5. Users

| User | Main need | Main screens |
| --- | --- | --- |
| Clinical operations lead | Fast, cited protocol summary and checklist | Dashboard, protocol workspace, checklist |
| Site coordinator | Clear visit tasks and patient screening view | Checklist, patients, review queue |
| QA reviewer | Check accuracy, citations, and test results | Agents, audit and metrics |
| Compliance reviewer | See decisions, flags, and full audit trail | Audit, agents, review queue |
| Product and engineering team | See agent stories, architecture, and stack | Agents, About |

## 6. Data policy

- Only synthetic protocols and synthetic patients are allowed.
- No real patient data, personal health information, or sponsor secrets.
- No secrets or env files in git. Keys come from runtime environment variables.
- Synthetic data is marked "SYNTHETIC" on every PDF page and in the UI.

## 7. Ticket board

The GitHub Issues board acts as the Jira-style ticket source. The Product
Manager Agent reads these tickets and turns them into stories, acceptance
criteria, and priorities. Each ticket has a Jira-style ID.

| Ticket | GitHub Issue | Priority | Story summary | Owner agent |
| --- | --- | --- | --- | --- |
| PROTO-101 | #1 | P0 | Upload protocol PDF and extract cited rules | Backend |
| PROTO-102 | #2 | P0 | Build rule data model and RAG index | Architect |
| PROTO-103 | #3 | P0 | Generate a site checklist from extracted rules | Backend |
| PROTO-104 | #4 | P0 | Screen synthetic patients and flag uncertain cases | Compliance |
| PROTO-105 | #5 | P0 | Upload an amendment and detect changed rules | Backend |
| PROTO-106 | #6 | P1 | Show six agents talking with structured messages | Product Manager |
| PROTO-107 | #7 | P0 | Add audit trail and observability metrics | Compliance |
| PROTO-108 | #8 | P1 | Build a distinct, accessible dashboard and brand | Frontend |
| PROTO-109 | #9 | P0 | Create labeled evaluation data and report accuracy | QA |
| PROTO-110 | #10 | P1 | Deploy publicly and publish the narrated demo | Architect |

## 8. User stories and acceptance criteria

### US-01 Upload and extract (PROTO-101, P0)

As a clinical operations lead, I want to upload a protocol PDF and receive
structured rules with page citations.

Acceptance criteria:

- The upload accepts PDF files only and rejects files over 20 MB.
- The pipeline extracts eligibility, visit, endpoint, safety, and data rules.
- Every rule stores a page number and a short quote from that page.
- The protocol workspace opens after upload and shows the extraction result.
- A failed or unreadable PDF returns a clear error and creates no broken record.

### US-02 Versioned data model and RAG (PROTO-102, P0)

As the system, we need a clear data model and a searchable index so every
feature reads from the same source of truth.

Acceptance criteria:

- Each protocol version stores its own rules, chunks, checklist, and metrics.
- PostgreSQL with pgvector stores embeddings in production.
- SQLite works for local tests and offline demos.
- A question about the protocol returns an answer with at least one citation,
  or clearly says that no clear answer was found.

### US-03 Site checklist (PROTO-103, P0)

As a site coordinator, I want a checklist of site tasks with owners and timing.

Acceptance criteria:

- Tasks come from visits, safety rules, data rules, and eligibility steps.
- Every task shows an owner role, timing, priority, source page, and quote.
- A user can mark a task as done or open again, and the change is logged.

### US-04 Synthetic patient screening (PROTO-104, P0)

As a reviewer, I want synthetic patients screened against the active protocol
with uncertain cases sent to a human review queue.

Acceptance criteria:

- A screening result is eligible, ineligible, or needs review.
- Each rule check shows pass, fail, or uncertain with its citation.
- A low confidence or non-machine-checkable rule forces needs review.
- A reviewer can accept or reject a flagged item with a note.
- Every review decision creates an audit event with the reviewer name.

### US-05 Amendment change detection (PROTO-105, P0)

As a protocol manager, I want to upload an amended PDF and see what changed.

Acceptance criteria:

- The system compares the new PDF with the active version.
- Changes are grouped as added, removed, or changed and labeled by rule type.
- Each change shows old text, new text, page citations, and changed fields.
- Unchanged rules do not appear as changes.
- The active version moves to the amendment while older versions stay stored.

### US-06 Agent collaboration room (PROTO-106, P1)

As a user, I want to see the six agents work together and resolve problems.

Acceptance criteria:

- Each message shows sender, receiver, kind, subject, body, and citations.
- Proposals, decisions, questions, disagreements, fixes, and approvals use
  clear, structured message kinds.
- Disagreements and fixes are visually easy to find.
- The same messages are exported to `docs/AGENT_LOG.md`.

### US-07 Audit trail and observability (PROTO-107, P0)

As a compliance reviewer, I want every decision logged and key metrics visible.

Acceptance criteria:

- Audit events record uploads, extraction, checklist changes, screenings,
  review flags, review decisions, amendments, answers, and agent runs.
- Metrics show latency, token cost, citation coverage, accuracy, and test coverage.
- The backend emits structured JSON logs and a Prometheus text endpoint.

### US-08 Distinct accessible dashboard and brand (PROTO-108, P1)

As a user, I want a clean dashboard that does not look like a generic AI template.

Acceptance criteria:

- The UI uses a custom warm paper and ink palette, editorial type, and a
  custom logo and favicon.
- Main screens work on desktop and mobile widths.
- Controls are reachable by keyboard and use clear focus styles.
- Status is never shown by color alone; text labels always appear too.

### US-09 Labeled evaluation and report (PROTO-109, P0)

As QA, I want a repeatable evaluation script and a labeled synthetic dataset.

Acceptance criteria:

- Report eligibility extraction accuracy, citation accuracy, visit schedule
  accuracy, and amendment change detection accuracy.
- Report test pass rate, latency, and cost per document.
- A single script writes `docs/EVALUATION.md` and a JSON result file from a real run.

### US-10 Public demo and narrated video (PROTO-110, P1)

As a reviewer, I want public links, screenshots, and a short narrated demo.

Acceptance criteria:

- The frontend and backend have public links tested from outside the app.
- The demo video is under two minutes, narrated in simple English, and shows
  a visible click pulse every time the cursor clicks.
- The README links the video at the top and includes screenshots, architecture,
  local setup, stack, agent roles, evaluation results, and limitations.

## 9. Priorities and release slices

| Slice | Contents | Exit check |
| --- | --- | --- |
| Slice 1: Trusted extraction | Upload, PDF text, rules, citations, RAG, schema | Backend tests pass |
| Slice 2: Site operations | Checklist, synthetic patients, review queue | Screening tests pass |
| Slice 3: Change control | Amendment upload, diff, version switch | Change detection eval passes |
| Slice 4: Team visibility | Agent room, audit trail, metrics, eval report | QA and compliance approve |
| Slice 5: Launch | Dashboard polish, brand, deploy, screenshots, video | Public links and demo pass |

## 10. Success metrics

| Metric | Target | How we measure it |
| --- | --- | --- |
| Eligibility extraction accuracy | 90% or higher | Labeled synthetic dataset |
| Citation accuracy | 95% or higher | Page and quote check against PDF |
| Visit schedule accuracy | 90% or higher | Labeled visit list |
| Amendment change detection F1 | 90% or higher | Labeled change sets |
| Test pass rate | 100% | Pytest and CI |
| Citation coverage | 100% | Rules and answers with citations |
| Median pipeline latency | Under 3 seconds | Stored stage timings |
| Cost per document (offline mode) | $0.00 | No paid LLM calls |
| Demo video length | Under 120 seconds | ffprobe |

## 11. Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Rule wording varies across protocols | Wrong or missed rules | Clear patterns, confidence scores, human review for weak matches |
| LLM output has no source | Unauditable answer | Store page and quote, block uncited answers |
| Amendment matching pairs wrong rules | Missed change | Hybrid structured and text similarity, labeled change eval |
| Low confidence auto-approved | Safety issue | Compliance gate sends uncertain items to human review |
| Public demo backend sleeps | Demo looks broken | Static snapshot mode in UI, clear status message, redeploy notes |
| Secrets leak into repo | Security issue | No env files, hygiene CI check, runtime env vars only |

## 12. Open questions

- Should scanned PDFs use OCR? Current answer: yes, Tesseract runs on pages
  without a text layer and OCR pages are recorded for review. Clinical-grade
  OCR validation is still out of scope.
- Should reviewers need login in production? Current answer: the demo uses two
  synthetic roles with signed tokens and role checks. A real deployment needs
  SSO, MFA, and shared rate limits.
- Should the system call a paid LLM by default? Current answer: no. Offline
  extraction is the default, and provider adapters are opt-in through env vars.

## 13. Definition of done

A story is done when its acceptance criteria pass, automated tests pass in CI,
the QA Tester Agent approves the pull request, and the Compliance and Audit
Agent confirms citations and audit logging. All comments, docs, and UI text use
simple English.
