# ProtocolPilot Evaluation Report

- Owner: QA Tester Agent
- Generated at: 2026-12-24T18:34:27.785974Z
- Dataset: labeled synthetic PDFs under `backend/data/protocols` and `backend/data/labels`
- Reproduce: `cd backend && python scripts/run_eval.py`

All data is synthetic. These numbers come from a real run of the code on the
bundled dataset. They do not prove performance on real protocols.

## 1. Headline results

| Metric | Result | Target | Status |
| --- | --- | --- | --- |
| Eligibility extraction accuracy (exact match Jaccard) | 100.0% | 90% or higher | Pass |
| Eligibility F1 | 100.0% | 90% or higher | Pass |
| Citation accuracy | 100.0% | 95% or higher | Pass |
| Visit schedule accuracy | 100.0% | 90% or higher | Pass |
| Amendment change detection F1 | 100.0% | 90% or higher | Pass |
| Amendment exact set match | 100.0% | 90% or higher | Pass |
| Test pass rate | 100.0% | 100% | Pass |
| Test coverage | 94.3% | 80% or higher | Pass |
| Median document latency | 120.4 ms | Under 3000 ms | Pass |
| P95 document latency | 190.5 ms | Tracked | Info |
| Cost per document | $0.0000 | $0.00 offline | Info |

## 2. Dataset

- Documents: 8 PDFs (4 base protocols and 4 amendments)
- Protocol numbers: HT-301, HT-402, HT-501, HT-601
- Synthetic patients: 12
- Total extracted rules: 224

Every PDF has 7 pages with the same section order: cover and background,
endpoints, eligibility, visit schedule, safety rules, data rules, and site
operations. The labels store the expected rules, pages, structured checks,
visits, and amendment changes.

## 3. Accuracy details

### Eligibility extraction

- Precision: 100.0%
- Recall: 100.0%
- F1: 100.0%
- Exact match accuracy: 100.0%
- True positives: 92, false positives: 0, false negatives: 0

A criterion counts as correct only when the type, normalized text, and
structured check (field, operator, value) all match the label.

### Citation accuracy

- Correct citations: 224 of 224 rules
- Citation accuracy: 100.0%

A citation is correct only when the page matches the label and the quote
appears on that PDF page. The extractor stores a quote for every rule.

### Visit schedule

- Precision: 100.0%
- Recall: 100.0%
- F1: 100.0%
- Exact match accuracy: 100.0%

A visit counts as correct only when the visit number, name, timing text,
assessment list, day window, and page all match the label.

### Amendment change detection

- Precision: 100.0%
- Recall: 100.0%
- F1: 100.0%
- Exact set match: 100.0% across 4 amendments
- True positives: 30, false positives: 0, false negatives: 0

A change counts as correct only when the rule type, change type (added,
removed, or changed), old text, and new text all match the label.

| Amendment | Expected | Detected | TP | FP | FN | Exact set match |
| --- | --- | --- | --- | --- | --- | --- |
| HT-301_v2.0_amendment.pdf | 8 | 8 | 8 | 0 | 0 | Yes |
| HT-402_v2.0_amendment.pdf | 7 | 7 | 7 | 0 | 0 | Yes |
| HT-501_v2.0_amendment.pdf | 7 | 7 | 7 | 0 | 0 | Yes |
| HT-601_v2.0_amendment.pdf | 8 | 8 | 8 | 0 | 0 | Yes |

### Detected changes

| Amendment | Rule type | Change | Fields changed | Significance |
| --- | --- | --- | --- | --- |
| HT-301_v2.0_amendment.pdf | endpoint | EP1 primary endpoint changed | wording | medium |
| HT-301_v2.0_amendment.pdf | inclusion | I1 inclusion criterion changed | value | high |
| HT-301_v2.0_amendment.pdf | inclusion | I4 inclusion criterion changed | value | high |
| HT-301_v2.0_amendment.pdf | inclusion | I8 inclusion criterion changed | wording | high |
| HT-301_v2.0_amendment.pdf | exclusion | E7 exclusion criterion added | - | high |
| HT-301_v2.0_amendment.pdf | visit | V4 visit changed | timing | high |
| HT-301_v2.0_amendment.pdf | safety | S5 safety rule added | - | high |
| HT-301_v2.0_amendment.pdf | data | D1 data rule changed | wording | medium |
| HT-402_v2.0_amendment.pdf | endpoint | EP4 secondary endpoint added | - | medium |
| HT-402_v2.0_amendment.pdf | inclusion | I4 inclusion criterion changed | value | high |
| HT-402_v2.0_amendment.pdf | inclusion | I5 inclusion criterion changed | value | high |
| HT-402_v2.0_amendment.pdf | exclusion | E5 exclusion criterion added | - | high |
| HT-402_v2.0_amendment.pdf | visit | V5 visit changed | timing | high |
| HT-402_v2.0_amendment.pdf | safety | S3 safety rule changed | wording | high |
| HT-402_v2.0_amendment.pdf | data | D1 data rule changed | wording | medium |
| HT-501_v2.0_amendment.pdf | endpoint | EP3 secondary endpoint changed | wording | medium |
| HT-501_v2.0_amendment.pdf | inclusion | I3 inclusion criterion changed | value | high |
| HT-501_v2.0_amendment.pdf | exclusion | E5 exclusion criterion added | - | high |
| HT-501_v2.0_amendment.pdf | visit | V3 visit changed | timing | high |
| HT-501_v2.0_amendment.pdf | safety | S2 safety rule changed | wording | high |
| HT-501_v2.0_amendment.pdf | safety | S5 safety rule added | - | high |
| HT-501_v2.0_amendment.pdf | data | D2 data rule changed | wording | medium |
| HT-601_v2.0_amendment.pdf | endpoint | EP1 primary endpoint changed | wording | medium |
| HT-601_v2.0_amendment.pdf | inclusion | I1 inclusion criterion changed | value | high |
| HT-601_v2.0_amendment.pdf | inclusion | I3 inclusion criterion changed | value | high |
| HT-601_v2.0_amendment.pdf | exclusion | E6 exclusion criterion added | - | high |
| HT-601_v2.0_amendment.pdf | visit | V4 visit changed | timing | high |
| HT-601_v2.0_amendment.pdf | safety | S2 safety rule changed | wording | high |
| HT-601_v2.0_amendment.pdf | safety | S5 safety rule added | - | high |
| HT-601_v2.0_amendment.pdf | data | D1 data rule changed | wording | medium |

## 4. Tests and coverage

- Tests passed: 78 of 78 executed tests
- Failed: 0
- Skipped: 2 (PostgreSQL and pgvector checks run in the CI Postgres job)
- Pass rate: 100.0%
- Backend coverage: 94.3% (Backend Python app, measured by pytest-cov.)
- Backend suite: 61 of 61 passed (100.0%), 2 skipped
- Frontend suite: 17 of 17 passed (100.0%), 10 test files

The evaluation script runs pytest with coverage and the frontend Vitest suite
after the accuracy run. The same tests run in GitHub Actions CI for every pull
request, including a PostgreSQL + pgvector job and a browser smoke test.

## 5. Latency and cost

- Median ingestion latency per document: 120.4 ms
- P95 ingestion latency per document: 190.5 ms
- Mean ingestion latency per document: 133.4 ms
- Total tokens: 0
- Cost per document: $0.0000
- Cost mode: offline deterministic (no paid LLM calls)

Latency covers the full pipeline for one document: PDF text read, extraction,
RAG indexing, checklist generation, rule review flags, and the six-agent
huddle. It does not include the HTTP upload overhead.

The offline engine makes no paid LLM calls, so the measured cost is $0.00 per
document. Provider adapters record tokens and cost when optional keys are set.

### Per-document results

| File | Kind | Rules | Ingestion ms | Extraction ms | Cost USD |
| --- | --- | --- | --- | --- | --- |
| HT-301_v1.0.pdf | base | 30 | 190.5 | 3.51 | 0.0000 |
| HT-301_v2.0_amendment.pdf | amendment | 32 | 142.3 | 2.39 | 0.0000 |
| HT-402_v1.0.pdf | base | 26 | 177.7 | 2.09 | 0.0000 |
| HT-402_v2.0_amendment.pdf | amendment | 28 | 116.5 | 2.21 | 0.0000 |
| HT-501_v1.0.pdf | base | 26 | 102.5 | 1.96 | 0.0000 |
| HT-501_v2.0_amendment.pdf | amendment | 28 | 113.8 | 2.06 | 0.0000 |
| HT-601_v1.0.pdf | base | 26 | 103.8 | 2.04 | 0.0000 |
| HT-601_v2.0_amendment.pdf | amendment | 28 | 120.4 | 2.17 | 0.0000 |

## 6. What these numbers mean and what they do not

- The synthetic dataset uses clear section headings and consistent wording.
  Real protocols vary much more, so real-world accuracy will be lower.
- The extractor is deterministic on purpose. Results are repeatable and easy
  to audit, but unusual wording can be missed or marked for human review.
- A 100% result on this small labeled set shows that the pipeline, parser,
  citation checks, and amendment matcher work as designed. It is not a claim
  that the system is ready for clinical use without more validation.

## 7. Raw data

- JSON report: `docs/eval_results.json`
- Copy used by the API: `backend/data/eval/latest.json`
- Labels: `backend/data/labels/*.json`
- Synthetic PDFs: `backend/data/protocols/*.pdf`
