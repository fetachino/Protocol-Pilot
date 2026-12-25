"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import AgentMessageCard, { RunStamp } from "@/components/AgentMessageCard";
import { EmptyState, Notice, SectionLabel, Stamp } from "@/components/ui";
import { getAgents, getProtocolRuns, getProtocols } from "@/lib/api";
import { AGENT_ORDER, REPO_URL, agentMeta } from "@/lib/agents";
import { formatMs, formatUsd, pluralize } from "@/lib/format";
import type { AgentInfo, AgentRun, ProtocolSummary } from "@/lib/types";
import { useApiReconnect } from "@/lib/useApiReconnect";

const AGENT_DUTIES: Record<string, string[]> = {
  product_manager: [
    "Reads the Jira-style ticket board and picks P0 work first.",
    "Writes user stories and acceptance criteria for each slice.",
  ],
  architect: [
    "Owns the API contract, data model, and agent workflow shape.",
    "Keeps the deployment plan simple and testable.",
  ],
  backend_developer: [
    "Builds PDF ingestion, extraction, RAG, screening, and amendments.",
    "Adds audit events, metrics, and clear error messages.",
  ],
  frontend_developer: [
    "Builds the dashboard, checklist, review queue, and audit views.",
    "Keeps every screen accessible and easy to read.",
  ],
  qa_tester: [
    "Writes and runs tests against the API contract and synthetic labels.",
    "Blocks a merge when citations, confidence, or tests fail.",
  ],
  compliance_auditor: [
    "Checks that every rule and answer has a real page citation.",
    "Sends low confidence items to a named human reviewer.",
  ],
};

const BRANCHES: Record<string, string> = {
  product_manager: "agent/product-manager",
  architect: "agent/architect",
  backend_developer: "agent/backend",
  frontend_developer: "agent/frontend",
  qa_tester: "agent/qa",
  compliance_auditor: "agent/compliance",
};

const COLOR_TONES: Record<string, "lime" | "teal" | "clay" | "amber" | "ink" | "moss"> = {
  lime: "lime",
  teal: "teal",
  clay: "clay",
  amber: "amber",
  ink: "ink",
  moss: "moss",
};

const FLOW_STEPS = [
  { agent: "product_manager", label: "Story and priority", detail: "Reads tickets, sets P0/P1 scope." },
  { agent: "architect", label: "Design check", detail: "Checks the flow against the API contract." },
  { agent: "backend_developer", label: "Extraction report", detail: "Shares rule counts, chunks, and citations." },
  { agent: "frontend_developer", label: "Review flow check", detail: "Confirms what a reviewer will see." },
  { agent: "qa_tester", label: "QA gate", detail: "Checks citations, confidence, and tests." },
  { agent: "backend_developer", label: "Disagreement → fix loop", detail: "QA blocks, Backend fixes, QA re-checks.", loop: true },
  { agent: "compliance_auditor", label: "Compliance decision", detail: "Approves, adds conditions, or blocks." },
];

export default function AgentsPage() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [roster, setRoster] = useState<AgentInfo[]>([]);
  const [latestRun, setLatestRun] = useState<AgentRun | null>(null);
  const [protocols, setProtocols] = useState<ProtocolSummary[]>([]);
  const [selectedProtocolId, setSelectedProtocolId] = useState<number | null>(null);
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<number | null>(null);
  const [runsLoading, setRunsLoading] = useState(false);
  const [reloadTick, setReloadTick] = useState(0);

  // If the page first loaded snapshot data, load live data when the API wakes.
  useApiReconnect(() => {
    setReloadTick((tick) => tick + 1);
  });

  useEffect(() => {
    let cancelled = false;
    async function load(): Promise<void> {
      try {
        const [agentsData, protocolData] = await Promise.all([getAgents(), getProtocols()]);
        if (cancelled) return;
        setRoster(agentsData.agents);
        setLatestRun(agentsData.latest_run);
        setProtocols(protocolData.protocols);
        const preferred =
          agentsData.latest_run?.protocol_id &&
          protocolData.protocols.some((protocol) => protocol.id === agentsData.latest_run?.protocol_id)
            ? agentsData.latest_run.protocol_id
            : protocolData.protocols[0]?.id ?? null;
        setSelectedProtocolId(preferred);
        setError(null);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load the agent roster.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [reloadTick]);

  useEffect(() => {
    if (selectedProtocolId === null) return;
    let cancelled = false;
    Promise.resolve()
      .then(() => {
        if (cancelled) return null;
        setRunsLoading(true);
        return getProtocolRuns(selectedProtocolId);
      })
      .then((data) => {
        if (cancelled || !data) return;
        setRuns(data.runs);
        setSelectedRunId(data.runs[0]?.id ?? null);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setRuns([]);
          setSelectedRunId(null);
          setError(err instanceof Error ? err.message : "Could not load agent runs.");
        }
      })
      .finally(() => {
        if (!cancelled) setRunsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedProtocolId, reloadTick]);

  const orderedRoster = useMemo(() => {
    if (roster.length === 0) return [];
    return [...roster].sort((a, b) => AGENT_ORDER.indexOf(a.key) - AGENT_ORDER.indexOf(b.key));
  }, [roster]);

  const activeRun = useMemo(() => {
    if (runs.length === 0) return null;
    return runs.find((run) => run.id === selectedRunId) ?? runs[0];
  }, [runs, selectedRunId]);

  const hasDisagreement = activeRun
    ? activeRun.messages.some((message) => message.kind === "disagreement")
    : false;

  const selectedProtocol = protocols.find((protocol) => protocol.id === selectedProtocolId) ?? null;

  return (
    <div>
      <header className="page-hero">
        <div>
          <p className="eyebrow">Agent huddle · Structured messages</p>
          <h1 className="display page-title">
            Six specialists.
            <br />
            One <em>huddle.</em>
          </h1>
          <p className="lede">
            Product, architecture, backend, frontend, QA, and compliance talk through short structured
            messages. They share rule counts, citations, confidence, disagreements, fixes, and a final
            decision. You can read every message in the app and in the repo agent log.
          </p>
        </div>
        <div className="page-hero-side">
          <Stamp tone="lime">Structured JSON payloads</Stamp>
          <Stamp tone="amber">QA can block a merge</Stamp>
          <Stamp tone="moss">Compliance logs every call</Stamp>
          <a
            className="section-head-link"
            href={`${REPO_URL}/blob/main/docs/AGENT_LOG.md`}
            target="_blank"
            rel="noreferrer"
          >
            Read docs/AGENT_LOG.md ↗
          </a>
        </div>
      </header>

      {loading ? (
        <div className="loading-panel" role="status">
          <span className="loading-plane" aria-hidden="true" />
          <span>Calling the huddle…</span>
        </div>
      ) : error && orderedRoster.length === 0 ? (
        <Notice tone="clay" title="Agents could not load">
          {error}
        </Notice>
      ) : (
        <>
          <section aria-labelledby="roster-title">
            <SectionLabel index="01">The crew</SectionLabel>
            <div className="section-head">
              <h2 id="roster-title">Who does what.</h2>
              <p>Each agent works on its own branch, opens a pull request, and waits for QA review and CI.</p>
            </div>
            <div className="roster-grid">
              {orderedRoster.map((agent, index) => {
                const meta = agentMeta(agent.key);
                const duties = AGENT_DUTIES[agent.key] ?? [];
                const tone = COLOR_TONES[agent.color] ?? "ink";
                return (
                  <article key={agent.key} className="roster-card">
                    <div className="roster-card-head">
                      <span
                        className={`agent-orb agent-badge-lg agent-${meta.color}`}
                        aria-hidden="true"
                        style={{ width: 48, height: 48, fontSize: "0.9rem" }}
                      >
                        {agent.short_name}
                      </span>
                      <div className="row-wrap" style={{ justifyContent: "flex-end" }}>
                        <Stamp tone={tone}>{String(index + 1).padStart(2, "0")}</Stamp>
                        {BRANCHES[agent.key] ? (
                          <span className="mini-chip">{BRANCHES[agent.key]}</span>
                        ) : null}
                      </div>
                    </div>
                    <h3>{agent.name}</h3>
                    <p>{agent.mission}</p>
                    <ul style={{ margin: 0, paddingLeft: 18, color: "var(--muted)", fontSize: "0.82rem", lineHeight: 1.5 }}>
                      {duties.map((duty) => (
                        <li key={duty}>{duty}</li>
                      ))}
                    </ul>
                    <div className="roster-focus">
                      <Stamp tone={tone}>{agent.focus}</Stamp>
                    </div>
                  </article>
                );
              })}
            </div>
          </section>

          <section className="ticket flow-panel" aria-labelledby="flow-title">
            <SectionLabel index="02">The flow</SectionLabel>
            <div className="section-head">
              <h2 id="flow-title">How a huddle moves.</h2>
              <p>
                A clean protocol produces 6 messages. When QA blocks, the graph adds a disagreement, a fix,
                a QA re-check, and a compliance note: 9 messages in all.
              </p>
            </div>
            <div className="flow-steps" aria-label="Agent workflow steps">
              {FLOW_STEPS.map((step, index) => {
                const meta = agentMeta(step.agent);
                return (
                  <div key={`${step.agent}-${step.label}`} style={{ display: "contents" }}>
                    <div className={`flow-step ${step.loop ? "flow-step-loop" : ""}`.trim()}>
                      <small>
                        {String(index + 1).padStart(2, "0")} · {meta.short_name}
                      </small>
                      <strong>{step.label}</strong>
                      <span>{step.detail}</span>
                    </div>
                    {index < FLOW_STEPS.length - 1 ? (
                      <span className="flow-arrow" aria-hidden="true">
                        →
                      </span>
                    ) : null}
                  </div>
                );
              })}
            </div>
            <p className="flow-note">
              The workflow is a real LangGraph state graph. Node order: Product Manager, Architect, Backend
              Developer, Frontend Developer, QA Tester, then either Backend fix and QA re-check, or straight
              to Compliance and Audit. Every message is saved in the database and written to the audit trail.
            </p>
          </section>

          <section aria-labelledby="transcript-title">
            <SectionLabel index="03">The transcript</SectionLabel>
            <div className="section-head">
              <h2 id="transcript-title">Read a real huddle.</h2>
              <p>
                Pick a protocol and a run. The transcript below comes straight from the backend database
                for the active version.
              </p>
            </div>

            <div className="transcript-controls">
              <label htmlFor="agent-protocol-select">
                Protocol
                <select
                  id="agent-protocol-select"
                  className="select-input"
                  value={selectedProtocolId ?? ""}
                  onChange={(event) => setSelectedProtocolId(Number(event.target.value))}
                >
                  {protocols.map((protocol) => (
                    <option key={protocol.id} value={protocol.id}>
                      {protocol.protocol_number} · {protocol.version_label} · {protocol.indication}
                    </option>
                  ))}
                </select>
              </label>
              <label htmlFor="agent-run-select">
                Huddle run
                <select
                  id="agent-run-select"
                  className="select-input"
                  value={activeRun?.id ?? ""}
                  onChange={(event) => setSelectedRunId(Number(event.target.value))}
                  disabled={runs.length === 0}
                >
                  {runs.length === 0 ? <option value="">No runs yet</option> : null}
                  {runs.map((run) => (
                    <option key={run.id} value={run.id}>
                      Run #{run.id} · {run.messages.length} messages · {formatMs(run.latency_ms)}
                    </option>
                  ))}
                </select>
              </label>
              {selectedProtocol ? (
                <Link className="btn btn-outline btn-sm" href={`/protocols/${selectedProtocol.id}`}>
                  Open protocol workspace →
                </Link>
              ) : null}
            </div>

            {error ? (
              <div style={{ marginBottom: 12 }}>
                <Notice tone="amber" title="Note">{error}</Notice>
              </div>
            ) : null}

            {runsLoading ? (
              <div className="loading-panel" role="status" style={{ minHeight: 180 }}>
                <span className="loading-plane" aria-hidden="true" />
                <span>Loading huddle runs…</span>
              </div>
            ) : !activeRun ? (
              <EmptyState title="No huddle runs for this protocol yet">
                Open the protocol workspace and press “Run agent huddle” to create one.
              </EmptyState>
            ) : (
              <>
                <div className="panel-card run-summary-card">
                  <div className="row-between">
                    <div>
                      <p className="panel-kicker">
                        Run #{activeRun.id} · {activeRun.run_type ?? "protocol_huddle"}
                      </p>
                      <h3>{activeRun.summary}</h3>
                    </div>
                    <RunStamp hasDisagreement={hasDisagreement} />
                  </div>
                  <div className="run-stats">
                    <span className="mini-chip">
                      <strong>{activeRun.messages.length}</strong>{" "}
                      {pluralize(activeRun.messages.length, "message")}
                    </span>
                    <span className="mini-chip">
                      <strong>{formatMs(activeRun.latency_ms)}</strong> latency
                    </span>
                    <span className="mini-chip">
                      <strong>{formatUsd(activeRun.cost_usd)}</strong> cost
                    </span>
                    <span className="mini-chip">
                      <strong>{activeRun.tokens}</strong> tokens
                    </span>
                    {selectedProtocol ? (
                      <span className="mini-chip">
                        {selectedProtocol.protocol_number} · {selectedProtocol.version_label}
                      </span>
                    ) : null}
                  </div>
                </div>
                <div className="thread">
                  {activeRun.messages.map((message) => (
                    <AgentMessageCard key={message.id} message={message} />
                  ))}
                </div>
              </>
            )}
          </section>

          <div style={{ marginTop: 26 }}>
            <Notice tone="ink" title="Latest run across the demo">
              {latestRun
                ? `${latestRun.summary} (${latestRun.messages.length} messages, ${formatMs(latestRun.latency_ms)}).`
                : "No huddle has run yet. Upload a protocol to start one."}
            </Notice>
          </div>
        </>
      )}
    </div>
  );
}
