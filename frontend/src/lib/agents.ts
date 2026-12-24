// Local agent names and colors so messages look right before the roster loads.

export interface AgentMeta {
  key: string;
  name: string;
  short_name: string;
  color: string;
  focus: string;
}

export const AGENT_META: Record<string, AgentMeta> = {
  product_manager: {
    key: "product_manager",
    name: "Product Manager Agent",
    short_name: "PM",
    color: "lime",
    focus: "Stories and priorities",
  },
  architect: {
    key: "architect",
    name: "Architect Agent",
    short_name: "AR",
    color: "teal",
    focus: "Design and contracts",
  },
  backend_developer: {
    key: "backend_developer",
    name: "Backend Developer Agent",
    short_name: "BE",
    color: "clay",
    focus: "Ingestion, RAG, and APIs",
  },
  frontend_developer: {
    key: "frontend_developer",
    name: "Frontend Developer Agent",
    short_name: "FE",
    color: "amber",
    focus: "Dashboard and review flows",
  },
  qa_tester: {
    key: "qa_tester",
    name: "QA Tester Agent",
    short_name: "QA",
    color: "ink",
    focus: "Tests and merge gates",
  },
  compliance_auditor: {
    key: "compliance_auditor",
    name: "Compliance and Audit Agent",
    short_name: "CA",
    color: "moss",
    focus: "Citations and human review",
  },
};

export const AGENT_ORDER = [
  "product_manager",
  "architect",
  "backend_developer",
  "frontend_developer",
  "qa_tester",
  "compliance_auditor",
];

export function agentMeta(key: string): AgentMeta {
  return (
    AGENT_META[key] ?? {
      key,
      name: key.replace(/_/g, " "),
      short_name: key.slice(0, 2).toUpperCase(),
      color: "ink",
      focus: "",
    }
  );
}

export const REPO_URL = "https://github.com/fetachino/Protocol-Pilot";

export const SAMPLE_FILES = {
  base: "HT-601_v1.0.pdf",
  amendment: "HT-601_v2.0_amendment.pdf",
};

/** Suggested questions for the Ask tab. */
export const ASK_SUGGESTIONS = [
  "What is the HbA1c range?",
  "When is Visit 4?",
  "What should sites do if eGFR falls below 30?",
  "What is the age limit?",
  "Who should sites call for cash reimbursement?",
];
