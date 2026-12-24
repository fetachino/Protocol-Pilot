import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import AgentMessageCard from "./AgentMessageCard";
import Logo, { LogoMark } from "./Logo";
import { AgentBadge, CitationCard, Confidence, PatientStatusStamp, StatusStamp } from "./ui";
import type { AgentMessage } from "@/lib/types";

const MESSAGE: AgentMessage = {
  id: 5,
  seq: 5,
  from_agent: "qa_tester",
  to_agent: "backend_developer",
  kind: "disagreement",
  subject: "Block auto-approval for I8",
  body: "I8 needs a human. I disagree with auto-approval.",
  structured: { rule_code: "I8", merge_gate: "blocked" },
  citations: [{ page: 3, quote: "Investigator believes the participant is likely to adhere.", section: "3. ELIGIBILITY CRITERIA" }],
  confidence: 0.9,
  created_at: "2026-01-02T03:04:05Z",
};

describe("Logo and brand mark", () => {
  it("renders the wordmark link and an accessible mark", () => {
    render(<Logo />);
    expect(screen.getByRole("link", { name: /ProtocolPilot home/i })).toBeInTheDocument();
    expect(screen.getByText("Protocol")).toBeInTheDocument();
    expect(screen.getByText("Pilot")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /ProtocolPilot logo/i })).toBeInTheDocument();
  });

  it("renders a standalone mark without a link", () => {
    render(<LogoMark size={32} />);
    expect(screen.getByRole("img", { name: /ProtocolPilot logo/i })).toHaveAttribute("width", "32");
  });
});

describe("small UI pieces", () => {
  it("shows citations with page and quote", () => {
    render(<CitationCard citation={{ page: 3, quote: "HbA1c between 7.0% and 10.5% at screening." }} compact />);
    expect(screen.getByText(/Page 3/)).toBeInTheDocument();
    expect(screen.getByText(/HbA1c between 7.0% and 10.5%/)).toBeInTheDocument();
  });

  it("labels screening and review statuses in plain words", () => {
    render(
      <div>
        <PatientStatusStamp status="needs_review" />
        <PatientStatusStamp status="eligible" />
        <StatusStamp status="resolved" />
      </div>,
    );
    expect(screen.getByText("Needs human review")).toBeInTheDocument();
    expect(screen.getByText("Eligible")).toBeInTheDocument();
    expect(screen.getByText("Resolved")).toBeInTheDocument();
  });

  it("shows agent initials and confidence", () => {
    render(
      <div>
        <AgentBadge agentKey="qa_tester" size="sm" />
        <Confidence value={0.6} />
      </div>,
    );
    expect(screen.getByText("QA")).toBeInTheDocument();
    expect(screen.getByText("QA Tester Agent")).toBeInTheDocument();
    expect(screen.getByText("60%")).toBeInTheDocument();
  });
});

describe("AgentMessageCard", () => {
  it("renders the route, kind, body, citation, and structured payload", () => {
    render(<AgentMessageCard message={MESSAGE} />);
    expect(screen.getByText("Block auto-approval for I8")).toBeInTheDocument();
    expect(screen.getByText("I8 needs a human. I disagree with auto-approval.")).toBeInTheDocument();
    expect(screen.getByText("disagreement")).toBeInTheDocument();
    expect(screen.getAllByText("QA").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("BE")).toBeInTheDocument();
    expect(screen.getByText(/Page 3/)).toBeInTheDocument();
    expect(screen.getByText("Structured payload")).toBeInTheDocument();
    expect(screen.getByText(/"rule_code": "I8"/)).toBeInTheDocument();
    expect(screen.getByText("90%")).toBeInTheDocument();
  });
});
