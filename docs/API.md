# ProtocolPilot API

- Owner: Architect Agent
- Base URL (local): `http://localhost:8000`
- API prefix: `/api`
- Content type: JSON unless noted. Uploads use `multipart/form-data`.
- Interactive docs: `/docs` (Swagger UI) and `/redoc` when the backend runs.
- Demo auth: two synthetic roles with signed bearer tokens. A production
  deployment should replace this with SSO.

## 1. Common rules

- Errors return `{"detail": "clear message"}` with status 400, 401, 403, 404,
  413, 422, 429, or 500.
- Write routes need an `Authorization: Bearer <token>` header from
  `POST /api/auth/login`. Read routes stay public.
- Roles: `coordinator` can upload, amend, screen, edit the checklist, and run
  the agent huddle; `reviewer` can resolve human review items. Other signed-in
  roles can ask cited questions.
- API responses include `X-Request-ID`, `X-Response-Time-Ms`,
  `X-RateLimit-Limit`, and `X-RateLimit-Remaining`. A rate-limited request gets
  `429` with `Retry-After`.
- File uploads accept PDF only, up to 20 MB. The file must start with `%PDF`.
- Timestamps are UTC ISO 8601 strings.
- All protocol facts include a citation: `{ "page": 3, "quote": "..." }`.
- Low confidence means `confidence < 0.75`. Such items always need review.

### Citation

```json
{ "page": 3, "quote": "Age 18 years or older at the time of informed consent.", "section": "3. ELIGIBILITY CRITERIA" }
```

### Rule

```json
{
  "id": 12,
  "code": "I1",
  "type": "inclusion",
  "subtype": null,
  "text": "Age 18 years or older at the time of informed consent.",
  "structured": { "field": "age", "op": ">=", "value": 18, "unit": "years" },
  "page": 3,
  "quote": "Age 18 years or older at the time of informed consent.",
  "section": "3. ELIGIBILITY CRITERIA",
  "confidence": 0.96,
  "needs_review": false,
  "review_reason": null
}
```

Rule types: `inclusion`, `exclusion`, `visit`, `endpoint`, `safety`, `data`.

Structured checks use:

```json
{ "field": "hba1c", "op": "between", "value": [7.0, 10.5], "unit": "%" }
{ "field": "egfr", "op": ">=", "value": 45, "unit": "mL/min/1.73 m2" }
{ "field": "diagnosis", "op": "==", "value": "type 2 diabetes" }
{ "field": "pregnant", "op": "==", "value": true }
```

Operators: `>=`, `>`, `<=`, `<`, `==`, `!=`, `between`.
If `structured` is `null`, the rule is not machine-checkable and the screening
result is `uncertain`.

### Counts

```json
{
  "rules_total": 26,
  "eligibility": 13,
  "visits": 6,
  "endpoints": 3,
  "safety": 5,
  "data": 3,
  "checklist_total": 13,
  "checklist_open": 13,
  "patients_total": 12,
  "eligible": 2,
  "ineligible": 7,
  "needs_review": 3,
  "not_screened": 0,
  "open_reviews": 4,
  "changes": 6,
  "citation_coverage": 1.0
}
```

## 2. Health and dashboard

### `GET /health`

Returns service status and active modes.

```json
{
  "status": "ok",
  "app": "ProtocolPilot API",
  "version": "1.0.0",
  "database": "sqlite",
  "queue": "inline",
  "llm_provider": "offline",
  "vector_store": "sqlite-cosine",
  "auth": "demo roles + signed token",
  "ocr": "tesseract"
}
```

### Demo sessions

`GET /api/auth/users` returns the two seeded synthetic accounts.

`POST /api/auth/login`

```json
{ "user_key": "coordinator" }
```

Returns `200` with `{ "token": "...", "user": { "key": "coordinator", "name": "Alex Rivera", "role": "coordinator", "title": "Study Coordinator" } }`.
Use `"reviewer"` for the Principal Reviewer. Unknown accounts return `401`.

`GET /api/auth/me` with a bearer token returns `{ "user": {...} }`.
Missing, expired, or invalid tokens return `401`. A signed-in user without the
needed role gets `403` with a plain message.

### `GET /api/dashboard`

Returns everything the home page needs.

```json
{
  "stats": {
    "protocols": 4,
    "active_versions": 4,
    "rules": 104,
    "open_reviews": 8,
    "patients": 12,
    "eligible": 3,
    "needs_review": 4,
    "amendments": 4
  },
  "recent_protocols": ["ProtocolSummary"],
  "agents": ["AgentInfo"],
  "latest_messages": ["AgentMessage"],
  "evaluation": { "overall_score": 1.0, "eligibility_accuracy": 1.0, "citation_accuracy": 1.0, "visit_accuracy": 1.0, "amendment_change_f1": 1.0 },
  "video_url": "demo/protocolpilot-demo.mp4"
}
```

### `GET /api/agents`

Returns the six-agent roster and the most recent run.

```json
{
  "agents": [
    {
      "key": "product_manager",
      "name": "Product Manager Agent",
      "short_name": "PM",
      "mission": "Reads tickets and writes clear stories, criteria, and priorities.",
      "color": "chartreuse"
    }
  ],
  "latest_run": { "id": 3, "summary": "...", "messages": ["AgentMessage"] }
}
```

## 3. Protocols

### `POST /api/protocols/upload`

Upload a base protocol PDF. Form field: `file` (PDF, required).

Returns `201` with `ProtocolDetail`. The pipeline extracts rules, builds the
RAG index, creates the checklist, runs the six-agent graph, logs audit events,
and stores stage metrics.

Errors:

- `401` missing or invalid demo session token, or `403` wrong role
- `400` file is empty or not a PDF
- `422` PDF has no readable text layer even after OCR (for example, a blank or damaged scan)
- `413` file is larger than 20 MB
- `422` PDF has no readable text layer

### `GET /api/protocols`

Returns `{ "protocols": [ProtocolSummary] }`.

`ProtocolSummary`:

```json
{
  "id": 1,
  "title": "A Phase 2b Study of GLX-301 in Adults With Type 2 Diabetes",
  "protocol_number": "HT-301",
  "sponsor": "Harborlight Therapeutics (synthetic)",
  "phase": "Phase 2b",
  "indication": "Type 2 diabetes",
  "description": "Synthetic protocol for demo use only.",
  "active_version_id": 2,
  "version_label": "2.0 Amendment 1",
  "created_at": "2026-12-23T10:00:00Z",
  "counts": { "...": "Counts object" },
  "is_demo": true
}
```

### `GET /api/protocols/{protocol_id}`

Returns `ProtocolDetail`:

```json
{
  "id": 1,
  "title": "...",
  "protocol_number": "HT-301",
  "sponsor": "...",
  "phase": "Phase 2b",
  "indication": "Type 2 diabetes",
  "description": "...",
  "created_at": "...",
  "is_demo": true,
  "active_version": {
    "id": 2,
    "version_label": "2.0 Amendment 1",
    "version_number": 2,
    "filename": "HT-301_v2.0_amendment.pdf",
    "source_type": "amendment",
    "page_count": 7,
    "uploaded_at": "...",
    "is_active": true,
    "extraction_ms": 84,
    "tokens": 0,
    "cost_usd": 0.0
  },
  "counts": { "...": "Counts object" },
  "rules": ["Rule"],
  "checklist": ["ChecklistItem"],
  "patients": ["PatientScreeningSummary"],
  "latest_amendment": "Amendment or null",
  "latest_agent_run": "AgentRun or null"
}
```

### `GET /api/protocols/{protocol_id}/rules?type=inclusion`

Returns `{ "rules": ["Rule"] }`. Optional `type` filters by rule type.

### `GET /api/protocols/{protocol_id}/ask`

Ask a question about the active version.

Request:

```json
{ "question": "What is the HbA1c range?", "top_k": 4 }
```

Response:

```json
{
  "answer": "The protocol states: \"HbA1c between 7.0% and 10.5% at screening.\" (Page 3).",
  "citations": [{ "page": 3, "quote": "HbA1c between 7.0% and 10.5% at screening.", "section": "3. ELIGIBILITY CRITERIA" }],
  "confidence": 0.82,
  "found": true,
  "latency_ms": 12
}
```

If no chunk is relevant, `found` is `false`, `citations` is empty, and the
answer says that no clear answer was found. This is not a factual claim.

## 4. Checklist

### `GET /api/protocols/{protocol_id}/checklist`

Returns `{ "items": ["ChecklistItem"] }`.

```json
{
  "id": 4,
  "title": "Confirm eligibility and consent before Visit 2",
  "description": "Check inclusion and exclusion criteria and record informed consent.",
  "category": "eligibility",
  "owner_role": "Study Coordinator",
  "timing": "Before Day 1",
  "priority": "high",
  "source_code": "ELIG",
  "page": 3,
  "quote": "INCLUSION CRITERIA",
  "status": "open"
}
```

### `PATCH /api/checklist/{item_id}`

Request: `{ "status": "done", "actor": "Site Coordinator" }`.
Status must be `open` or `done`. Returns the updated `ChecklistItem`.
Writes an audit event.

## 5. Synthetic patients, screening, and reviews

### `GET /api/protocols/{protocol_id}/patients`

Returns `{ "patients": ["PatientScreeningSummary"] }`.

`PatientScreeningSummary`:

```json
{
  "patient": {
    "id": 1,
    "subject_code": "SYN-001",
    "age": 54,
    "sex": "F",
    "summary": "54 years, type 2 diabetes, HbA1c 8.1%, eGFR 72",
    "attributes": { "diagnosis": "type 2 diabetes", "hba1c": 8.1, "egfr": 72, "bmi": 31.0 }
  },
  "screening": {
    "id": 1,
    "status": "eligible",
    "confidence": 0.94,
    "summary": "Meets every machine-checkable rule.",
    "checks": [
      {
        "rule_id": 12,
        "code": "I1",
        "type": "inclusion",
        "text": "Age 18 years or older at the time of informed consent.",
        "result": "pass",
        "rationale": "age is 54, which meets >= 18.",
        "confidence": 0.96,
        "citation": { "page": 3, "quote": "Age 18 years or older at the time of informed consent.", "section": "3. ELIGIBILITY CRITERIA" }
      }
    ],
    "created_at": "..."
  }
}
```

`screening` is `null` before screening. Results: `eligible`, `ineligible`,
`needs_review`. Checks: `pass`, `fail`, `uncertain`.

### `POST /api/protocols/{protocol_id}/screen`

Screens all synthetic patients against the active version, or only the IDs in
`patient_ids`.

Request: `{ "patient_ids": [1, 2], "actor": "Study Coordinator" }`
(`patient_ids` optional; omit to screen all).

Response:

```json
{
  "results": ["ScreeningResult"],
  "counts": { "eligible": 2, "ineligible": 7, "needs_review": 3 },
  "open_reviews": ["ReviewItem"]
}
```

Each run logs audit events and flags low confidence items for review.

### `GET /api/protocols/{protocol_id}/reviews?status=open`

Returns `{ "reviews": ["ReviewItem"] }`. Status can be `open`, `resolved`, or
`all` (default `open`).

`ReviewItem`:

```json
{
  "id": 5,
  "protocol_id": 1,
  "version_id": 2,
  "kind": "screening",
  "ref_id": 9,
  "title": "SYN-004 needs human review",
  "reason": "Rule I8 needs human judgment and cannot be machine-checked.",
  "confidence": 0.55,
  "status": "open",
  "decision": null,
  "reviewer": null,
  "note": null,
  "created_at": "...",
  "resolved_at": null
}
```

`kind` is `rule`, `screening`, or `answer`.

### `POST /api/reviews/{review_id}/resolve`

Request:

```json
{ "decision": "accept", "reviewer": "Dr. Maya Chen", "note": "Investigator confirmed adherence is likely." }
```

`decision` is `accept` or `reject`. This route needs a `reviewer` session
token. The stored reviewer name comes from the session user, so the audit row
shows the signed-in reviewer.

- For a `screening` review, `accept` marks the screening `eligible` and
  `reject` marks it `ineligible`.
- For a `rule` review, `accept` confirms the rule and re-screens affected
  patients for the active version; `reject` keeps the rule blocked.
- The review is marked resolved and an audit event is written.

Returns the updated `ReviewItem`.

## 6. Amendments

### `POST /api/protocols/{protocol_id}/amendments`

Upload an amended PDF. Form field: `file` (PDF, required).

Returns `201`:

```json
{
  "amendment": {
    "id": 1,
    "protocol_id": 1,
    "from_version": { "id": 1, "version_label": "1.0 Original" },
    "to_version": { "id": 2, "version_label": "2.0 Amendment 1" },
    "filename": "HT-301_v2.0_amendment.pdf",
    "summary": "6 changes found: 1 added, 0 removed, 5 changed.",
    "stats": { "added": 1, "removed": 0, "changed": 5, "total": 6 },
    "changes": [
      {
        "id": 10,
        "change_type": "changed",
        "rule_type": "inclusion",
        "title": "I1 changed",
        "old_text": "Age 18 years or older at the time of informed consent.",
        "new_text": "Age 21 years or older at the time of informed consent.",
        "old_page": 3,
        "new_page": 3,
        "old_quote": "Age 18 years or older at the time of informed consent.",
        "new_quote": "Age 21 years or older at the time of informed consent.",
        "fields_changed": ["value"],
        "significance": "high",
        "confidence": 0.95
      }
    ],
    "created_at": "..."
  },
  "protocol": "ProtocolDetail"
}
```

`change_type` is `added`, `removed`, or `changed`. `significance` is `high`,
`medium`, or `low`.

### `GET /api/protocols/{protocol_id}/amendments`

Returns `{ "amendments": ["Amendment"] }`, newest first.

### `GET /api/amendments/{amendment_id}`

Returns one `Amendment`.

## 7. Agents

### `GET /api/protocols/{protocol_id}/agents`

Returns `{ "runs": ["AgentRun"] }`, newest first. Each run includes its
messages.

### `POST /api/protocols/{protocol_id}/agents/run`

Runs the six-agent LangGraph workflow for the active version and returns
`AgentRun` with `201`.

`AgentMessage`:

```json
{
  "id": 21,
  "seq": 5,
  "from_agent": "qa_tester",
  "to_agent": "backend_developer",
  "kind": "disagreement",
  "subject": "Block auto-approval for I8",
  "body": "I8 needs human judgment. I disagree with auto-approval until every uncertain screening is routed to a human.",
  "structured": { "rule_code": "I8", "action": "route_to_human_review" },
  "citations": [{ "page": 3, "quote": "Investigator believes the participant is likely to adhere to the study schedule.", "section": "3. ELIGIBILITY CRITERIA" }],
  "confidence": 0.9,
  "created_at": "..."
}
```

Message kinds: `proposal`, `decision`, `handoff`, `review`, `disagreement`,
`fix`, `flag`, `approval`, `log`.

`AgentRun`:

```json
{
  "id": 2,
  "protocol_id": 1,
  "version_id": 2,
  "run_type": "protocol_huddle",
  "status": "completed",
  "started_at": "...",
  "finished_at": "...",
  "latency_ms": 38,
  "tokens": 0,
  "cost_usd": 0.0,
  "summary": "QA raised one gate, Backend fixed it, Compliance approved with conditions.",
  "messages": ["AgentMessage"]
}
```

## 8. Audit and metrics

### `GET /api/protocols/{protocol_id}/audit?limit=100`

Returns `{ "events": ["AuditEvent"] }`, newest first. Limit is 1 to 500.

`AuditEvent`:

```json
{
  "id": 33,
  "actor": "Compliance and Audit Agent",
  "action": "compliance_decision",
  "entity_type": "protocol_version",
  "entity_id": 2,
  "summary": "Approved with conditions: 2 low confidence items require human review.",
  "details": { "citation_coverage": 1.0, "low_confidence": 2 },
  "citations": [],
  "confidence": 1.0,
  "created_at": "..."
}
```

Audit actions: `protocol_uploaded`, `extraction_completed`, `rag_indexed`,
`checklist_generated`, `checklist_updated`, `screening_run`,
`review_flagged`, `review_resolved`, `amendment_uploaded`,
`amendment_diffed`, `agent_run_started`, `agent_message`, `agent_run_completed`,
`compliance_decision`, `answer_served`, `answer_not_found`.

### `GET /api/protocols/{protocol_id}/audit/export`

Returns all audit events as `{ "protocol_id": 1, "exported_at": "...", "events": [...] }`.

### `GET /api/metrics`

Returns app metrics and evaluation summary:

```json
{
  "documents_processed": 8,
  "total_rules": 208,
  "citation_coverage": 1.0,
  "median_pipeline_latency_ms": 212,
  "p95_pipeline_latency_ms": 320,
  "cost_per_document_usd": 0.0,
  "total_tokens": 0,
  "total_cost_usd": 0.0,
  "evaluation": {
    "eligibility_accuracy": 1.0,
    "citation_accuracy": 1.0,
    "visit_accuracy": 1.0,
    "amendment_change_f1": 1.0,
    "amendment_exact_match": 1.0,
    "test_pass_rate": 1.0,
    "test_coverage": 0.9,
    "cost_per_document_usd": 0.0,
    "median_latency_ms": 180
  }
}
```

### `GET /api/evaluation`

Returns the latest evaluation report JSON, or `{ "available": false }` if no
report has been generated.

The `tests` block holds the combined test result. `passed`, `total`,
`pass_rate`, and `skipped` cover both suites. `coverage` is the backend Python
coverage from pytest-cov. `backend` and `frontend` hold each suite's own
counts. `test_pass_rate` in `/api/metrics` uses the same combined pass rate.

```json
"tests": {
  "passed": 59,
  "failed": 0,
  "skipped": 2,
  "total": 59,
  "pass_rate": 1.0,
  "coverage": 0.9244,
  "coverage_scope": "Backend Python app, measured by pytest-cov.",
  "backend": { "passed": 42, "failed": 0, "skipped": 2, "total": 42, "pass_rate": 1.0, "coverage": 0.9244 },
  "frontend": { "passed": 17, "failed": 0, "skipped": 0, "total": 17, "pass_rate": 1.0, "suites": 4 },
  "note": "Combined backend pytest and frontend Vitest suites."
}
```

### `GET /metrics`

Returns Prometheus text format with counters and histograms:
`protocolpilot_requests_total`, `protocolpilot_request_latency_ms`,
`protocolpilot_documents_total`, `protocolpilot_rules_total`,
`protocolpilot_tokens_total`, `protocolpilot_cost_usd_total`.

### `POST /api/demo/reset`

Deletes all local demo rows and re-seeds from the bundled synthetic PDFs.
Returns `{ "status": "ok", "protocols": 4 }`. Demo only. Not for real data.

## 9. Frontend mapping

| Screen | Main calls |
| --- | --- |
| Dashboard `/` | `GET /api/dashboard`, `POST /api/protocols/upload`, `POST /api/demo/reset` |
| Session card (all pages) | `GET /api/auth/users`, `POST /api/auth/login`, `GET /api/auth/me` |
| Protocol workspace `/protocols/{id}` | `GET /api/protocols/{id}`, `POST /api/protocols/{id}/ask`, `POST /api/protocols/{id}/screen`, `POST /api/reviews/{id}/resolve`, `PATCH /api/checklist/{id}`, `POST /api/protocols/{id}/amendments`, `POST /api/protocols/{id}/agents/run` |
| Agents `/agents` | `GET /api/agents`, `GET /api/protocols/{id}/agents` |
| About `/about` | static page, `GET /health` for live mode badge |

## 10. Versioning

The demo uses `/api` without a version prefix. A production release should
add `/api/v1`, auth, rate limits, and paging for large audit logs.
