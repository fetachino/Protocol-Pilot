import { describe, expect, it } from "vitest";

import { AGENT_META, AGENT_ORDER, ASK_SUGGESTIONS, agentMeta } from "./agents";

describe("agent helpers", () => {
  it("keeps six agents in the huddle order", () => {
    expect(AGENT_ORDER).toEqual([
      "product_manager",
      "architect",
      "backend_developer",
      "frontend_developer",
      "qa_tester",
      "compliance_auditor",
    ]);
    expect(AGENT_ORDER.map((key) => AGENT_META[key].short_name)).toEqual(["PM", "AR", "BE", "FE", "QA", "CA"]);
  });

  it("returns a safe fallback for an unknown agent", () => {
    const meta = agentMeta("mystery_agent");
    expect(meta.name).toBe("mystery agent");
    expect(meta.short_name).toBe("MY");
    expect(meta.color).toBe("ink");
  });

  it("offers a refusal question in the ask suggestions", () => {
    expect(ASK_SUGGESTIONS.some((question) => question.includes("cash reimbursement"))).toBe(true);
  });
});
