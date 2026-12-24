# ProtocolPilot compliance and audit notes

This page is written by the Compliance and Audit Agent. It explains how the
system protects citations, human decisions, and the audit trail. It is a
demo on synthetic data, so it is not a regulatory validation package.

> All data in this project is synthetic. Do not upload real patient data.

## 1. Controls

| Control | What it does | Where it lives | Evidence |
| --- | --- | --- | --- |
| Citation gate | Every rule must store a page and a quote. The quote must appear on that PDF page. If any citation is missing or wrong, the compliance agent returns `blocked` and does not approve the version. | `backend/app/citations.py`, `backend/app/agents/graph.py` | `test_invalid_citation_blocks_compliance`, evaluation citation accuracy 100% (224 of 224), agent log shows 116 of 116 active rules valid |
| Answer citations | Every answer from Ask returns page citations, or an honest "not found" message when no page supports an answer. | `backend/app/services/rag.py`, `POST /api/protocols/{id}/ask` | `test_ask_returns_cited_answers`, `test_ask_validation_and_missing_protocol`, browser smoke ask step |
| Human in the loop | Low confidence rules score below the threshold (0.75 by default in `backend/app/config.py`) and rules that need human judgment are flagged. Screening marks those patients `needs_review`. The system never auto-approves them. | `backend/app/services/screening.py`, `backend/app/agents/graph.py` | `test_low_confidence_creates_disagreement_fix_and_conditions`, `test_screen_patients_flags_review_and_resolves`, `test_reject_rule_review_keeps_rule_flagged` |
| Named reviewer | A human decision records the reviewer name, the decision, a note, and the time. The API rejects an empty reviewer name. | `POST /api/reviews/{id}/resolve` | `test_screen_patients_flags_review_and_resolves`, browser smoke review step |
| Audit trail | Uploads, extraction, RAG indexing, checklist generation, screening, review flags and decisions, checklist updates, amendments, agent messages, agent runs, answers, and compliance decisions each write an audit row with actor, time, summary, details, and citations. | `backend/app/observability.py`, `backend/app/routers/operations.py` | `test_checklist_update_and_audit`, agent log section 7, browser smoke audit export step |
| Agent traceability | Every agent message is stored with sender, receiver, kind, subject, body, structured data, citations, and confidence. Disagreements, fixes, and flags are visible in the app and in `docs/AGENT_LOG.md`. | `backend/app/agents/service.py` | `test_clean_huddle_has_six_messages_and_full_approval`, `test_low_confidence_creates_disagreement_fix_and_conditions` |
| Synthetic data only | All four protocols, eight PDFs, twelve patients, and the labeled answers are synthetic. The UI and logs say so. | `backend/data/`, `docs/EVALUATION.md` | Dataset manifest and labels in `backend/data/` |
| Demo roles and rate limits | Signed demo tokens separate Coordinator actions (upload, screen, checklist, amendments) from Reviewer decisions. Write routes check the role and the API limits requests per client IP. | `backend/app/auth.py`, `backend/app/rate_limit.py`, routers | `test_auth.py`, browser smoke role switch |
| OCR evidence | Textless PDF pages go through Tesseract OCR. The version metadata and extraction audit row keep `ocr_pages`, so reviewers can see which pages came from OCR. | `backend/app/services/pdf.py`, `backend/app/services/pipeline.py` | `test_ocr.py` |

## 2. Audit actions written by the seeded demo

These counts come from the generated `docs/AGENT_LOG.md` on a fresh demo seed:

| Audit action | Meaning | Rows |
| --- | --- | --- |
| `agent_message` | One audit row for each decision, disagreement, fix, approval, or flag from the agent huddle | 24 |
| `agent_run_completed` | One agent huddle finished | 8 |
| `checklist_generated` | Site checklist tasks were created from rules | 8 |
| `compliance_decision` | Compliance approved, approved with conditions, or blocked a version | 8 |
| `extraction_completed` | Rules and citations were extracted from a PDF | 8 |
| `rag_indexed` | Page chunks were embedded and stored | 8 |
| `amendment_diffed` | Changes between the old and new version were computed | 4 |
| `amendment_uploaded` | An amendment PDF was uploaded | 4 |
| `protocol_uploaded` | A base protocol PDF was uploaded | 4 |
| `screening_run` | All synthetic patients were screened for a version | 4 |
| `review_flagged` | An item was sent to a named human reviewer | 3 |
| `review_resolved` | A human reviewer accepted or rejected a flagged item | 1 (from the log export example) |

The audit trail is available at `GET /api/protocols/{id}/audit`, at
`GET /api/audit`, and as a JSON download in the protocol Audit tab. The full
export includes the protocol id, export time, and every event.

## 3. Agent disagreements we acted on

These are real events from the project, not made up examples:

1. QA found that low confidence rule I8 could have been auto-approved. QA sent
   a disagreement, Backend added a screening gate that marks uncertain cases
   as `needs_review`, and Compliance approved only with the condition that a
   named reviewer decides. This is visible in the featured agent log run and
   in `backend/app/agents/graph.py`.
2. QA found the frontend header hard-coded "Screen 12 patients". Frontend
   changed it to use the patient count from the API. The review is in
   `docs/AGENT_LOG.md` and the fix is commit `e98243f`.
3. QA found the About page showed test coverage as "n/a" because it read a
   different field name than the API returned. Frontend now reads
   `tests.coverage` and shows the backend and frontend test counts.

## 4. Known gaps before real clinical use

- **Demo login is not production identity.** Two synthetic accounts with signed
  tokens cover role checks, but real use needs SSO, MFA, shared rate limits,
  and site-level data limits.
- **No electronic signature.** Reviewer names come from the signed-in demo
  session and are recorded, but there is no 21 CFR Part 11 style signature,
  identity proof, or two-person check.
- **No retention or legal hold policy.** The demo reset button deletes local
  demo rows. A real system needs append-only audit storage, retention rules,
  and backup.
- **OCR needs human validation.** Scanned pages are read with Tesseract and the
  pages used are recorded, but OCR is not validated for clinical documents.
  Reviewers should check quotes from OCR pages before use.
- **Small labeled set.** Accuracy is measured on 4 synthetic base protocols
  and 4 amendments. Real protocols vary more and need a larger validation set.
- **No PHI controls.** The system is for synthetic data only. Real use needs
  encryption, access logs, breach monitoring, and a privacy review.
- **LLM providers are optional.** The default extractor is deterministic and
  offline. If an external LLM provider is enabled, the deployer must review
  its data handling agreement and cost limits.
