// Shared API types. They match docs/API.md and the FastAPI serializers.

export interface DemoUser {
  key: string;
  name: string;
  role: "coordinator" | "reviewer" | string;
  title: string;
}

export interface AuthSession {
  token: string;
  user: DemoUser;
}

export type RuleType = "inclusion" | "exclusion" | "visit" | "endpoint" | "safety" | "data";

export type ScreeningStatus = "eligible" | "ineligible" | "needs_review" | "not_screened";

export interface Citation {
  page: number;
  quote: string;
  section?: string | null;
}

export interface StructuredRule {
  field?: string;
  op?: string;
  value?: unknown;
  unit?: string;
  rule_number?: number;
  visit_number?: number;
  name?: string;
  timing?: string;
  assessments?: string[];
  category?: string;
  [key: string]: unknown;
}

export interface Rule {
  id: number;
  code: string;
  type: RuleType;
  subtype: string | null;
  text: string;
  structured: StructuredRule | null;
  page: number;
  quote: string;
  section: string;
  confidence: number;
  needs_review: boolean;
  review_reason: string | null;
}

export interface Counts {
  rules_total: number;
  eligibility: number;
  inclusion: number;
  exclusion: number;
  visits: number;
  endpoints: number;
  safety: number;
  data: number;
  checklist_total: number;
  checklist_open: number;
  patients_total: number;
  eligible: number;
  ineligible: number;
  needs_review: number;
  not_screened: number;
  open_reviews: number;
  changes: number;
  citation_coverage: number;
}

export interface ProtocolSummary {
  id: number;
  title: string;
  protocol_number: string;
  sponsor: string;
  phase: string;
  indication: string;
  description: string;
  active_version_id: number;
  version_label: string;
  created_at: string;
  counts: Counts;
  is_demo: boolean;
}

export interface ProtocolVersion {
  id: number;
  version_label: string;
  version_number: number;
  filename: string;
  source_type: string;
  page_count: number;
  uploaded_at: string;
  is_active: boolean;
  extraction_ms: number;
  tokens: number;
  cost_usd: number;
}

export interface ChecklistItem {
  id: number;
  title: string;
  description: string;
  category: string;
  owner_role: string;
  timing: string;
  priority: string;
  source_code: string;
  page: number;
  quote: string;
  status: "open" | "done";
  done_at?: string | null;
}

export interface Patient {
  id: number;
  subject_code: string;
  age: number;
  sex: string;
  summary: string;
  attributes: Record<string, unknown>;
}

export interface ScreeningCheck {
  rule_id: number;
  code: string;
  type: RuleType;
  text: string;
  result: "pass" | "fail" | "uncertain";
  rationale: string;
  confidence: number;
  citation: Citation;
}

export interface Screening {
  id: number;
  status: "eligible" | "ineligible" | "needs_review";
  confidence: number;
  summary: string;
  checks: ScreeningCheck[];
  created_at: string;
}

export interface PatientRow {
  patient: Patient;
  screening: Screening | null;
}

export interface ReviewItem {
  id: number;
  protocol_id: number;
  version_id: number;
  kind: "rule" | "screening" | "answer";
  ref_id: number;
  title: string;
  reason: string;
  confidence: number;
  status: "open" | "resolved";
  decision: "accept" | "reject" | null;
  reviewer: string | null;
  note: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface Change {
  id: number;
  change_type: "added" | "removed" | "changed";
  rule_type: RuleType;
  title: string;
  old_text: string;
  new_text: string;
  old_page: number | null;
  new_page: number | null;
  old_quote: string;
  new_quote: string;
  fields_changed: string[];
  significance: "high" | "medium" | "low";
  confidence: number;
}

export interface Amendment {
  id: number;
  protocol_id: number;
  from_version: { id: number; version_label: string };
  to_version: { id: number; version_label: string };
  filename: string;
  summary: string;
  stats: { added: number; removed: number; changed: number; total: number };
  created_at: string;
  changes?: Change[];
}

export interface AgentMessage {
  id: number;
  seq: number;
  from_agent: string;
  to_agent: string;
  kind: string;
  subject: string;
  body: string;
  structured: Record<string, unknown>;
  citations: Citation[];
  confidence: number;
  created_at: string;
}

export interface AgentRun {
  id: number;
  protocol_id?: number;
  version_id?: number;
  run_type?: string;
  status?: string;
  started_at?: string;
  finished_at?: string;
  latency_ms: number;
  tokens: number;
  cost_usd: number;
  summary: string;
  messages: AgentMessage[];
}

export interface AgentInfo {
  key: string;
  name: string;
  short_name: string;
  mission: string;
  focus: string;
  color: string;
}

export interface ProtocolDetail {
  id: number;
  title: string;
  protocol_number: string;
  sponsor: string;
  phase: string;
  indication: string;
  description: string;
  created_at: string;
  is_demo: boolean;
  active_version: ProtocolVersion;
  counts: Counts;
  rules: Rule[];
  checklist: ChecklistItem[];
  patients: PatientRow[];
  latest_amendment: Amendment | null;
  latest_agent_run: AgentRun | null;
}

export interface AuditEvent {
  id: number;
  actor: string;
  action: string;
  entity_type: string;
  entity_id: number;
  summary: string;
  details: Record<string, unknown>;
  citations: Citation[];
  confidence: number;
  created_at: string;
}

export interface EvaluationSummary {
  overall_score?: number;
  eligibility_accuracy?: number;
  citation_accuracy?: number;
  visit_accuracy?: number;
  amendment_change_f1?: number;
  amendment_exact_match?: number;
  test_pass_rate?: number;
  test_coverage?: number;
  cost_per_document_usd?: number;
  median_latency_ms?: number;
  generated_at?: string;
}

export interface EvaluationReport {
  available?: boolean;
  generated_at?: string;
  dataset?: Record<string, number>;
  eligibility?: {
    true_positive: number;
    false_positive: number;
    false_negative: number;
    precision: number;
    recall: number;
    f1: number;
    accuracy: number;
  };
  citation?: { accuracy: number; correct: number; rules_checked: number };
  visits?: {
    true_positive: number;
    false_positive: number;
    false_negative: number;
    precision: number;
    recall: number;
    f1: number;
    accuracy: number;
  };
  amendments?: {
    true_positive: number;
    false_positive: number;
    false_negative: number;
    precision: number;
    recall: number;
    f1: number;
    accuracy: number;
    exact_match_accuracy: number;
    amendments_checked: number;
  };
  latency_ms?: { median: number; p95: number; mean?: number };
  cost?: { per_document_usd: number; total_usd?: number };
  tests?: {
    passed?: number;
    failed?: number;
    skipped?: number;
    total?: number;
    pass_rate?: number;
    coverage?: number | null;
    coverage_percent?: number | null;
    coverage_scope?: string;
    backend?: { passed?: number; total?: number; skipped?: number; pass_rate?: number };
    frontend?: { passed?: number; total?: number; skipped?: number; pass_rate?: number; suites?: number };
  };
  per_document?: Array<Record<string, unknown>>;
  amendments_detail?: Array<Record<string, unknown>>;
}

export interface DashboardData {
  stats: {
    protocols: number;
    active_versions: number;
    rules: number;
    open_reviews: number;
    patients: number;
    eligible: number;
    needs_review: number;
    amendments: number;
  };
  recent_protocols: ProtocolSummary[];
  agents: AgentInfo[];
  latest_messages: AgentMessage[];
  latest_run: AgentRun | null;
  evaluation: EvaluationSummary | null;
  video_url: string;
}

export interface AgentsPayload {
  agents: AgentInfo[];
  latest_run: AgentRun | null;
}

export interface MetricsPayload {
  documents_processed: number;
  total_rules: number;
  citation_coverage: number;
  median_pipeline_latency_ms: number;
  p95_pipeline_latency_ms: number;
  cost_per_document_usd: number;
  total_tokens: number;
  total_cost_usd: number;
  evaluation: EvaluationSummary | null;
}

export interface HealthPayload {
  status: string;
  app: string;
  version: string;
  database: string;
  queue: string;
  llm_provider: string;
  vector_store: string;
  auth?: string;
  ocr?: string;
}

export interface AskResponse {
  answer: string;
  citations: Citation[];
  confidence: number;
  found: boolean;
  latency_ms: number;
}

export interface ScreenResponse {
  results: unknown[];
  counts: { eligible: number; ineligible: number; needs_review: number };
  open_reviews: ReviewItem[];
}
