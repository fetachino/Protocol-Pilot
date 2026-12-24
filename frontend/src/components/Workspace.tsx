"use client";

import Link from "next/link";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type RefObject,
} from "react";

import AgentMessageCard, { RunStamp } from "@/components/AgentMessageCard";
import {
  AgentBadge,
  CitationCard,
  Confidence,
  EmptyState,
  Meter,
  Notice,
  PatientStatusStamp,
  Stamp,
  StatusStamp,
} from "@/components/ui";
import {
  askQuestion,
  exportAudit,
  getAudit,
  getProtocol,
  getReviews,
  loadSamplePdf,
  resolveReview,
  runAgentHuddle,
  screenPatients,
  updateChecklistItem,
  uploadAmendment,
} from "@/lib/api";
import { ASK_SUGGESTIONS, SAMPLE_FILES, agentMeta } from "@/lib/agents";
import {
  formatDate,
  formatMs,
  formatPercent,
  formatUsd,
  pluralize,
  titleCase,
  truncate,
} from "@/lib/format";
import type {
  AgentRun,
  Amendment,
  AskResponse,
  AuditEvent,
  ChecklistItem,
  ProtocolDetail,
  ReviewItem,
  Rule,
  RuleType,
} from "@/lib/types";

type TabKey =
  | "overview"
  | "rules"
  | "checklist"
  | "patients"
  | "reviews"
  | "amendments"
  | "agents"
  | "audit"
  | "ask";

type FeedbackTone = "moss" | "clay" | "amber" | "ink";

interface Feedback {
  tone: FeedbackTone;
  title?: string;
  text: string;
}

const TABS: Array<{ key: TabKey; label: string }> = [
  { key: "overview", label: "Overview" },
  { key: "rules", label: "Rules" },
  { key: "checklist", label: "Checklist" },
  { key: "patients", label: "Patients" },
  { key: "reviews", label: "Reviews" },
  { key: "amendments", label: "Amendments" },
  { key: "agents", label: "Agents" },
  { key: "audit", label: "Audit" },
  { key: "ask", label: "Ask" },
];

const RULE_TYPES: Array<{ key: "all" | RuleType; label: string }> = [
  { key: "all", label: "All" },
  { key: "inclusion", label: "Inclusion" },
  { key: "exclusion", label: "Exclusion" },
  { key: "visit", label: "Visits" },
  { key: "endpoint", label: "Endpoints" },
  { key: "safety", label: "Safety" },
  { key: "data", label: "Data" },
];

function errorText(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

function structValue(value: unknown): string {
  if (Array.isArray(value)) return value.join(" to ");
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (value === null || value === undefined) return "";
  return String(value);
}

function structuredChips(rule: Rule): string[] {
  const structured = rule.structured;
  if (!structured) return [];
  const chips: string[] = [];
  if (structured.field && structured.op) {
    const unit = structured.unit ? ` ${structured.unit}` : "";
    chips.push(`${structured.field} ${structured.op} ${structValue(structured.value)}${unit}`);
  }
  const skip = new Set(["field", "op", "value", "unit", "day_start", "day_end"]);
  for (const [key, value] of Object.entries(structured)) {
    if (skip.has(key) || value === null || value === undefined || value === "") continue;
    chips.push(`${key}: ${structValue(value)}`);
  }
  return chips;
}

export default function Workspace({ protocolId }: { protocolId: number }) {
  const [protocol, setProtocol] = useState<ProtocolDetail | null>(null);
  const [reviews, setReviews] = useState<ReviewItem[]>([]);
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [tab, setTab] = useState<TabKey>("overview");
  const [busy, setBusy] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<Feedback | null>(null);

  const [reviewerName, setReviewerName] = useState("Dr. Maya Chen");
  const [reviewNotes, setReviewNotes] = useState<Record<number, string>>({});

  const [amendmentFile, setAmendmentFile] = useState<File | null>(null);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<AskResponse | null>(null);
  const amendmentInputRef = useRef<HTMLInputElement>(null);

  const loadAll = useCallback(async (): Promise<boolean> => {
    try {
      const detail = await getProtocol(protocolId);
      const [reviewsRes, auditRes] = await Promise.all([
        getReviews(protocolId, "all"),
        getAudit(protocolId, 200),
      ]);
      setProtocol(detail);
      setReviews(reviewsRes.reviews);
      setAudit(auditRes.events);
      setLoadError(null);
      return true;
    } catch (error) {
      const message = errorText(error, "Could not load this protocol.");
      setFeedback({ tone: "clay", title: "Refresh failed", text: message });
      return false;
    }
  }, [protocolId]);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getProtocol(protocolId), getReviews(protocolId, "all"), getAudit(protocolId, 200)])
      .then(([detail, reviewsRes, auditRes]) => {
        if (cancelled) return;
        setProtocol(detail);
        setReviews(reviewsRes.reviews);
        setAudit(auditRes.events);
        setLoadError(null);
      })
      .catch((error: unknown) => {
        if (!cancelled) setLoadError(errorText(error, "Could not load this protocol."));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [protocolId]);

  const openReviews = useMemo(() => {
    if (!protocol) return [];
    return reviews.filter(
      (review) => review.version_id === protocol.active_version.id && review.status === "open",
    );
  }, [protocol, reviews]);

  async function handleRunHuddle(): Promise<void> {
    setBusy("huddle");
    setFeedback(null);
    try {
      const run = await runAgentHuddle(protocolId);
      await loadAll();
      setTab("agents");
      setFeedback({
        tone: "moss",
        title: "Agent huddle complete",
        text: `${run.summary} (${run.messages.length} messages, ${formatMs(run.latency_ms)}).`,
      });
    } catch (error) {
      setFeedback({ tone: "clay", title: "Agent huddle failed", text: errorText(error, "Could not run the huddle.") });
    } finally {
      setBusy(null);
    }
  }

  async function handleScreen(): Promise<void> {
    setBusy("screen");
    setFeedback(null);
    try {
      const result = await screenPatients(protocolId);
      await loadAll();
      setTab("patients");
      setFeedback({
        tone: "moss",
        title: "Screening complete",
        text: `${result.counts.eligible} eligible, ${result.counts.ineligible} ineligible, ${result.counts.needs_review} need human review. ${result.open_reviews.length} open ${pluralize(result.open_reviews.length, "review")} for this version.`,
      });
    } catch (error) {
      setFeedback({ tone: "clay", title: "Screening failed", text: errorText(error, "Could not screen patients.") });
    } finally {
      setBusy(null);
    }
  }

  async function handleToggleCheck(item: ChecklistItem): Promise<void> {
    const nextStatus = item.status === "done" ? "open" : "done";
    setBusy(`check-${item.id}`);
    setFeedback(null);
    setProtocol((current) =>
      current
        ? {
            ...current,
            checklist: current.checklist.map((entry) =>
              entry.id === item.id ? { ...entry, status: nextStatus } : entry,
            ),
          }
        : current,
    );
    try {
      await updateChecklistItem(item.id, nextStatus);
      await loadAll();
      setFeedback({
        tone: "moss",
        text:
          nextStatus === "done"
            ? `Marked “${truncate(item.title, 64)}” as done.`
            : `Reopened “${truncate(item.title, 64)}”.`,
      });
    } catch (error) {
      setFeedback({ tone: "clay", title: "Checklist not saved", text: errorText(error, "Could not update the item.") });
      await loadAll();
    } finally {
      setBusy(null);
    }
  }

  async function handleResolve(review: ReviewItem, decision: "accept" | "reject"): Promise<void> {
    const name = reviewerName.trim();
    if (!name) {
      setFeedback({
        tone: "amber",
        title: "Reviewer name needed",
        text: "Type the name of the person who made this decision. It goes into the audit trail.",
      });
      return;
    }
    setBusy(`review-${review.id}`);
    setFeedback(null);
    try {
      await resolveReview(review.id, {
        decision,
        reviewer: name,
        note: reviewNotes[review.id] ?? "",
      });
      setReviewNotes((current) => ({ ...current, [review.id]: "" }));
      await loadAll();
      setFeedback({
        tone: "moss",
        title: "Review resolved",
        text: `“${review.title}” was ${decision === "accept" ? "accepted" : "rejected"} by ${name}. The decision is in the audit trail.`,
      });
    } catch (error) {
      setFeedback({ tone: "clay", title: "Review not saved", text: errorText(error, "Could not resolve the review.") });
    } finally {
      setBusy(null);
    }
  }

  function pickAmendmentFile(next: File | null): void {
    setFeedback(null);
    if (!next) {
      setAmendmentFile(null);
      return;
    }
    if (!next.name.toLowerCase().endsWith(".pdf")) {
      setFeedback({ tone: "clay", title: "PDF only", text: "The amendment must be a PDF file." });
      return;
    }
    if (next.size > 20 * 1024 * 1024) {
      setFeedback({ tone: "clay", title: "File too large", text: "The amendment must be 20 MB or smaller." });
      return;
    }
    setAmendmentFile(next);
  }

  function onAmendmentInput(event: ChangeEvent<HTMLInputElement>): void {
    pickAmendmentFile(event.target.files?.[0] ?? null);
  }

  async function handleUseSampleAmendment(): Promise<void> {
    setFeedback(null);
    try {
      const sample = await loadSamplePdf(SAMPLE_FILES.amendment);
      setAmendmentFile(sample);
      setFeedback({
        tone: "ink",
        text: "Sample amendment loaded. Press “Compare amendment” to extract, diff, and switch the active version.",
      });
    } catch (error) {
      setFeedback({ tone: "clay", title: "Sample not loaded", text: errorText(error, "Could not load the sample amendment.") });
    }
  }

  async function handleAmendmentUpload(): Promise<void> {
    if (!amendmentFile) {
      setFeedback({ tone: "amber", title: "Pick an amendment first", text: "Choose a synthetic amendment PDF or load the sample." });
      return;
    }
    setBusy("amend");
    setFeedback(null);
    try {
      const response = await uploadAmendment(protocolId, amendmentFile);
      setProtocol(response.protocol);
      setAmendmentFile(null);
      if (amendmentInputRef.current) amendmentInputRef.current.value = "";
      await loadAll();
      setTab("amendments");
      setFeedback({
        tone: "moss",
        title: "Amendment compared",
        text: `${response.amendment.summary} The active version is now ${response.amendment.to_version.version_label}.`,
      });
    } catch (error) {
      setFeedback({ tone: "clay", title: "Amendment failed", text: errorText(error, "Could not compare the amendment.") });
    } finally {
      setBusy(null);
    }
  }

  async function handleAsk(questionArg?: string): Promise<void> {
    const nextQuestion = (questionArg ?? question).trim();
    if (nextQuestion.length < 2) {
      setFeedback({ tone: "amber", title: "Add a question", text: "Type at least two characters." });
      return;
    }
    setQuestion(nextQuestion);
    setBusy("ask");
    setFeedback(null);
    try {
      const response = await askQuestion(protocolId, nextQuestion);
      setAnswer(response);
      setBusy(null);
      // Refresh the audit trail in the background so the answer shows right away.
      void loadAll();
    } catch (error) {
      setFeedback({ tone: "clay", title: "Question failed", text: errorText(error, "Could not answer the question.") });
      setBusy(null);
    }
  }

  async function handleExportAudit(): Promise<void> {
    setBusy("export");
    setFeedback(null);
    try {
      const data = await exportAudit(protocolId);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `protocolpilot-audit-${protocol?.protocol_number ?? protocolId}.json`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setFeedback({ tone: "moss", text: `Exported ${data.events.length} audit ${pluralize(data.events.length, "event")}.` });
    } catch (error) {
      setFeedback({ tone: "clay", title: "Export failed", text: errorText(error, "Could not export the audit trail.") });
    } finally {
      setBusy(null);
    }
  }

  if (loading) {
    return (
      <div className="loading-panel" role="status">
        <span className="loading-plane" aria-hidden="true" />
        <span>Loading protocol workspace…</span>
      </div>
    );
  }

  if (loadError || !protocol) {
    return (
      <div className="stack">
        <div className="breadcrumb">
          <Link href="/">Flight deck</Link>
        </div>
        <Notice tone="clay" title="Protocol could not load">
          {loadError ?? "This protocol was not found."}
        </Notice>
        <div>
          <Link className="btn btn-primary" href="/">
            Back to the flight deck
          </Link>
        </div>
      </div>
    );
  }

  const counts = protocol.counts;
  const checklistDone = Math.max(0, counts.checklist_total - counts.checklist_open);
  const checklistProgress = counts.checklist_total > 0 ? checklistDone / counts.checklist_total : 0;
  const activeReviews = reviews.filter((review) => review.version_id === protocol.active_version.id);
  const openCount = openReviews.length;
  const isAmendmentVersion = protocol.active_version.version_number > 1;
  const screenedCount = protocol.patients.filter((row) => row.screening).length;

  const tabCounts: Partial<Record<TabKey, { value: number; alert?: boolean }>> = {
    rules: { value: protocol.rules.length },
    checklist: { value: counts.checklist_open },
    reviews: { value: openCount, alert: openCount > 0 },
    amendments: { value: counts.changes },
    agents: { value: protocol.latest_agent_run?.messages.length ?? 0 },
    audit: { value: audit.length },
  };

  const activeTab = TABS.find((item) => item.key === tab) ?? TABS[0];

  return (
    <div>
      {/* Workspace header */}
      <header className="workspace-head">
        <div className="breadcrumb">
          <Link href="/">Flight deck</Link>
          <span className="breadcrumb-slash">/</span>
          <span>{protocol.protocol_number}</span>
          <span className="breadcrumb-slash">/</span>
          <span>{activeTab.label}</span>
        </div>

        <div className="workspace-title-row">
          <div>
            <p className="eyebrow eyebrow-plain">
              {protocol.protocol_number} · {protocol.phase} · {protocol.sponsor}
            </p>
            <h1 className="workspace-title">{protocol.title}</h1>
            <div className="workspace-meta">
              <Stamp tone={isAmendmentVersion ? "clay" : "ink"}>v{protocol.active_version.version_label}</Stamp>
              <span>
                Source: <strong>{protocol.active_version.filename}</strong>
              </span>
              <span>{protocol.active_version.page_count} pages</span>
              <span>{protocol.is_demo ? "Bundled synthetic demo" : "Uploaded synthetic PDF"}</span>
            </div>
          </div>

          <div className="workspace-actions">
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => void handleRunHuddle()}
              disabled={busy !== null}
            >
              {busy === "huddle" ? "Agents talking…" : "Run agent huddle"}
            </button>
            <button
              type="button"
              className="btn btn-clay"
              onClick={() => void handleScreen()}
              disabled={busy !== null}
            >
              {busy === "screen"
                ? "Screening…"
                : screenedCount > 0
                  ? "Re-screen patients"
                  : `Screen ${counts.patients_total} patients`}
            </button>
          </div>
        </div>

        <div className="workspace-stats" aria-label="Protocol at a glance">
          <div className="workspace-stat">
            <small>Rules</small>
            <strong>{counts.rules_total}</strong>
          </div>
          <div className="workspace-stat">
            <small>Citation coverage</small>
            <strong>{formatPercent(counts.citation_coverage)}</strong>
            <Meter value={counts.citation_coverage} tone="moss" />
          </div>
          <div className="workspace-stat">
            <small>Checklist done</small>
            <strong>
              {checklistDone}/{counts.checklist_total}
            </strong>
            <Meter value={checklistProgress} tone="lime" />
          </div>
          <div className="workspace-stat">
            <small>Eligible</small>
            <strong>{counts.eligible}</strong>
          </div>
          <div className={`workspace-stat ${openCount > 0 ? "workspace-stat-alert" : ""}`.trim()}>
            <small>Open human gates</small>
            <strong>{openCount}</strong>
          </div>
          <div className="workspace-stat">
            <small>Latest changes</small>
            <strong>{counts.changes}</strong>
          </div>
        </div>
      </header>

      {/* Tabs */}
      <div className="tabbar" role="tablist" aria-label="Protocol sections">
        {TABS.map((item) => {
          const count = tabCounts[item.key];
          const active = tab === item.key;
          return (
            <button
              key={item.key}
              type="button"
              role="tab"
              id={`tab-${item.key}`}
              aria-selected={active}
              aria-controls={`panel-${item.key}`}
              className={`tab ${active ? "tab-active" : ""}`.trim()}
              onClick={() => setTab(item.key)}
            >
              {item.label}
              {count && count.value > 0 ? (
                <span className={`tab-count ${count.alert ? "tab-count-alert" : ""}`.trim()}>{count.value}</span>
              ) : null}
            </button>
          );
        })}
      </div>

      {feedback ? (
        <div id="workspace-feedback" style={{ marginBottom: 16 }}>
          <Notice tone={feedback.tone} title={feedback.title}>
            {feedback.text}
          </Notice>
        </div>
      ) : null}

      <section
        id={`panel-${tab}`}
        role="tabpanel"
        aria-labelledby={`tab-${tab}`}
        className="tab-panel"
        tabIndex={-1}
      >
        {tab === "overview" ? (
          <OverviewTab protocol={protocol} openReviews={openReviews} onOpenTab={setTab} />
        ) : null}

        {tab === "rules" ? <RulesTab rules={protocol.rules} /> : null}

        {tab === "checklist" ? (
          <ChecklistTab protocol={protocol} busy={busy} onToggle={(item) => void handleToggleCheck(item)} />
        ) : null}

        {tab === "patients" ? (
          <PatientsTab protocol={protocol} busy={busy} onScreen={() => void handleScreen()} />
        ) : null}

        {tab === "reviews" ? (
          <ReviewsTab
            reviews={activeReviews}
            protocol={protocol}
            busy={busy}
            reviewerName={reviewerName}
            setReviewerName={setReviewerName}
            notes={reviewNotes}
            setNote={(reviewId, value) => setReviewNotes((current) => ({ ...current, [reviewId]: value }))}
            onResolve={(review, decision) => void handleResolve(review, decision)}
          />
        ) : null}

        {tab === "amendments" ? (
          <AmendmentsTab
            protocol={protocol}
            amendmentFile={amendmentFile}
            inputRef={amendmentInputRef}
            busy={busy}
            onInput={onAmendmentInput}
            onUseSample={() => void handleUseSampleAmendment()}
            onUpload={() => void handleAmendmentUpload()}
            onClear={() => {
              setAmendmentFile(null);
              if (amendmentInputRef.current) amendmentInputRef.current.value = "";
            }}
          />
        ) : null}

        {tab === "agents" ? (
          <AgentsTab protocol={protocol} busy={busy} onRun={() => void handleRunHuddle()} />
        ) : null}

        {tab === "audit" ? (
          <AuditTab audit={audit} busy={busy} onExport={() => void handleExportAudit()} />
        ) : null}

        {tab === "ask" ? (
          <AskTab
            question={question}
            setQuestion={setQuestion}
            answer={answer}
            busy={busy}
            onAsk={(value) => void handleAsk(value)}
          />
        ) : null}
      </section>
    </div>
  );
}

/* ==========================================================================
   Overview
   ========================================================================== */

function OverviewTab({
  protocol,
  openReviews,
  onOpenTab,
}: {
  protocol: ProtocolDetail;
  openReviews: ReviewItem[];
  onOpenTab: (tab: TabKey) => void;
}) {
  const version = protocol.active_version;
  const latest = protocol.latest_amendment;
  const run = protocol.latest_agent_run;
  const recentMessages = run ? run.messages.slice(-3) : [];

  return (
    <div className="panel-grid">
      <div className="span-7 stack">
        <div className="panel-card">
          <p className="panel-kicker">Active version</p>
          <h3>
            {version.version_label} <span className="muted">· {version.filename}</span>
          </h3>
          <dl className="fact-list">
            <div className="kv">
              <dt>Version number</dt>
              <dd>{version.version_number}</dd>
            </div>
            <div className="kv">
              <dt>Source type</dt>
              <dd>{titleCase(version.source_type)}</dd>
            </div>
            <div className="kv">
              <dt>Pages</dt>
              <dd>{version.page_count}</dd>
            </div>
            <div className="kv">
              <dt>Uploaded</dt>
              <dd>{formatDate(version.uploaded_at)}</dd>
            </div>
            <div className="kv">
              <dt>Extraction time</dt>
              <dd>{formatMs(version.extraction_ms)}</dd>
            </div>
            <div className="kv">
              <dt>Token cost</dt>
              <dd>
                {formatUsd(version.cost_usd)} · {version.tokens} tokens
              </dd>
            </div>
          </dl>
          <div className="coverage-bar">
            <div className="coverage-bar-head">
              <span>Citation coverage</span>
              <span>{formatPercent(protocol.counts.citation_coverage)}</span>
            </div>
            <Meter value={protocol.counts.citation_coverage} tone="moss" />
          </div>
          <div className="chip-row" style={{ marginTop: 14 }}>
            <span className="mini-chip mini-chip-moss">
              <strong>{protocol.counts.inclusion}</strong> inclusion
            </span>
            <span className="mini-chip mini-chip-clay">
              <strong>{protocol.counts.exclusion}</strong> exclusion
            </span>
            <span className="mini-chip">
              <strong>{protocol.counts.visits}</strong> visits
            </span>
            <span className="mini-chip">
              <strong>{protocol.counts.endpoints}</strong> endpoints
            </span>
            <span className="mini-chip">
              <strong>{protocol.counts.safety}</strong> safety
            </span>
            <span className="mini-chip">
              <strong>{protocol.counts.data}</strong> data
            </span>
          </div>
        </div>

        <div className="panel-card">
          <p className="panel-kicker">Open human gates</p>
          <h3>
            {openReviews.length > 0
              ? `${openReviews.length} ${pluralize(openReviews.length, "item")} need a person`
              : "Nothing is waiting for review"}
          </h3>
          {openReviews.length === 0 ? (
            <p className="muted" style={{ fontSize: "0.88rem" }}>
              Every low confidence item on this version has been reviewed, or none were found.
            </p>
          ) : (
            <div className="stack">
              {openReviews.slice(0, 4).map((review) => (
                <div key={review.id} className="row-between" style={{ alignItems: "flex-start" }}>
                  <div>
                    <strong>{review.title}</strong>
                    <p className="muted" style={{ margin: "2px 0 0", fontSize: "0.82rem" }}>
                      {review.reason}
                    </p>
                  </div>
                  <Stamp tone={review.kind === "rule" ? "amber" : "clay"}>{review.kind}</Stamp>
                </div>
              ))}
              <div>
                <button type="button" className="btn btn-outline btn-sm" onClick={() => onOpenTab("reviews")}>
                  Open review queue <span className="arrow">→</span>
                </button>
              </div>
            </div>
          )}
        </div>

        <div className="panel-card">
          <p className="panel-kicker">Site checklist</p>
          <div className="row-between">
            <h3 style={{ marginBottom: 0 }}>
              {protocol.counts.checklist_total - protocol.counts.checklist_open} of{" "}
              {protocol.counts.checklist_total} tasks done
            </h3>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => onOpenTab("checklist")}>
              Open checklist →
            </button>
          </div>
          <p className="muted" style={{ margin: "8px 0 0", fontSize: "0.86rem" }}>
            Each task has an owner, timing, and a page citation from the protocol.
          </p>
        </div>
      </div>

      <div className="span-5 stack">
        <div className="panel-card">
          <p className="panel-kicker">Latest amendment</p>
          {latest ? (
            <>
              <h3>{latest.summary}</h3>
              <p className="muted" style={{ fontSize: "0.83rem", marginBottom: 10 }}>
                {latest.from_version.version_label} <span aria-hidden="true">→</span>{" "}
                {latest.to_version.version_label} · {latest.filename}
              </p>
              <div className="chip-row" style={{ marginBottom: 12 }}>
                <span className="mini-chip mini-chip-moss">
                  <strong>{latest.stats.added}</strong> added
                </span>
                <span className="mini-chip mini-chip-clay">
                  <strong>{latest.stats.removed}</strong> removed
                </span>
                <span className="mini-chip mini-chip-amber">
                  <strong>{latest.stats.changed}</strong> changed
                </span>
              </div>
              <ol className="stack" style={{ margin: "0 0 12px", paddingLeft: 18, fontSize: "0.85rem" }}>
                {(latest.changes ?? []).slice(0, 3).map((change) => (
                  <li key={change.id}>{change.title}</li>
                ))}
              </ol>
              <button type="button" className="btn btn-outline btn-sm" onClick={() => onOpenTab("amendments")}>
                Compare changes <span className="arrow">→</span>
              </button>
            </>
          ) : (
            <>
              <h3>No amendment yet</h3>
              <p className="muted" style={{ fontSize: "0.86rem" }}>
                Upload a synthetic amendment PDF to see a rule-by-rule diff and switch the active version.
              </p>
              <button type="button" className="btn btn-outline btn-sm" onClick={() => onOpenTab("amendments")}>
                Upload an amendment <span className="arrow">→</span>
              </button>
            </>
          )}
        </div>

        <div className="panel-card panel-card-dark">
          <p className="panel-kicker">Latest huddle</p>
          {run ? (
            <>
              <h3 style={{ color: "var(--paper)" }}>{run.summary}</h3>
              <div className="chip-row" style={{ marginBottom: 12 }}>
                <span className="kind-chip">{run.messages.length} messages</span>
                <span className="kind-chip">{formatMs(run.latency_ms)}</span>
                <span className="kind-chip">{formatUsd(run.cost_usd)}</span>
              </div>
              <div className="stack">
                {recentMessages.map((message) => (
                  <div key={message.id} className="row-wrap" style={{ alignItems: "flex-start", gap: 8 }}>
                    <AgentBadge agentKey={message.from_agent} size="sm" showName={false} />
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <p style={{ margin: 0, color: "var(--paper)", fontSize: "0.85rem", fontWeight: 600 }}>
                        {message.subject}
                      </p>
                      <small style={{ color: "rgba(244,238,225,0.62)", fontSize: "0.73rem" }}>
                        {agentMeta(message.from_agent).short_name} → {agentMeta(message.to_agent).short_name} ·{" "}
                        {message.kind}
                      </small>
                    </div>
                  </div>
                ))}
              </div>
              <div style={{ marginTop: 14 }}>
                <button
                  type="button"
                  className="btn btn-lime btn-sm"
                  onClick={() => onOpenTab("agents")}
                >
                  Read all messages <span className="arrow">→</span>
                </button>
              </div>
            </>
          ) : (
            <>
              <h3 style={{ color: "var(--paper)" }}>No huddle has run yet</h3>
              <p>The six agents review citations, confidence, and QA gates together.</p>
              <button type="button" className="btn btn-lime btn-sm" onClick={() => onOpenTab("agents")}>
                Open the agents tab →
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

/* ==========================================================================
   Rules
   ========================================================================== */

function RulesTab({ rules }: { rules: Rule[] }) {
  const [typeFilter, setTypeFilter] = useState<"all" | RuleType>("all");
  const [query, setQuery] = useState("");

  const countsByType = useMemo(() => {
    const counts: Record<string, number> = { all: rules.length };
    rules.forEach((rule) => {
      counts[rule.type] = (counts[rule.type] ?? 0) + 1;
    });
    return counts;
  }, [rules]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return rules.filter((rule) => {
      if (typeFilter !== "all" && rule.type !== typeFilter) return false;
      if (!q) return true;
      return `${rule.code} ${rule.text} ${rule.quote} ${rule.section} ${rule.type}`.toLowerCase().includes(q);
    });
  }, [rules, typeFilter, query]);

  return (
    <div>
      <div className="filter-bar" role="group" aria-label="Filter rules by type">
        {RULE_TYPES.map((type) => (
          <button
            key={type.key}
            type="button"
            className={`chip-btn ${typeFilter === type.key ? "chip-btn-active" : ""}`.trim()}
            onClick={() => setTypeFilter(type.key)}
            aria-pressed={typeFilter === type.key}
          >
            {type.label} <small>{countsByType[type.key] ?? 0}</small>
          </button>
        ))}
        <input
          className="text-input filter-search"
          type="search"
          placeholder="Search rules, codes, pages…"
          aria-label="Search rules"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </div>

      <p className="muted" style={{ fontSize: "0.82rem", marginBottom: 12 }}>
        Showing {filtered.length} of {rules.length} {pluralize(rules.length, "rule")}. Every rule carries the
        exact page and quote it came from.
      </p>

      {filtered.length === 0 ? (
        <EmptyState title="No rules match this filter">
          Try another rule type or clear the search box.
        </EmptyState>
      ) : (
        <div className="rule-list">
          {filtered.map((rule) => {
            const chips = structuredChips(rule);
            return (
              <article
                key={rule.id}
                className={`rule-card ${rule.needs_review ? "rule-card-review" : ""}`.trim()}
              >
                <div className="rule-code-block">
                  <span className="rule-code">{rule.code}</span>
                  <span className="rule-type-tag">{titleCase(rule.subtype ?? rule.type)}</span>
                    {rule.needs_review ? <Stamp tone="amber">Review</Stamp> : null}
                </div>
                <div className="rule-main">
                  <p className="rule-text">{rule.text}</p>
                  {chips.length > 0 ? (
                    <div className="rule-struct">
                      {chips.slice(0, 5).map((chip) => (
                        <span key={chip} className="struct-chip">
                          {chip}
                        </span>
                      ))}
                    </div>
                  ) : null}
                  <CitationCard
                    citation={{ page: rule.page, quote: rule.quote, section: rule.section }}
                    compact
                  />
                  {rule.needs_review && rule.review_reason ? (
                    <p className="rule-review-note">Needs a human: {rule.review_reason}</p>
                  ) : null}
                  <div className="rule-foot">
                    <span className="mono muted">
                      Page {rule.page} · {rule.type}
                    </span>
                    <Confidence value={rule.confidence} />
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}

/* ==========================================================================
   Checklist
   ========================================================================== */

const CATEGORY_ORDER = ["eligibility", "visit", "safety", "data"];

function ChecklistTab({
  protocol,
  busy,
  onToggle,
}: {
  protocol: ProtocolDetail;
  busy: string | null;
  onToggle: (item: ChecklistItem) => void;
}) {
  const items = protocol.checklist;
  const done = items.filter((item) => item.status === "done").length;
  const progress = items.length > 0 ? done / items.length : 0;

  const groups = useMemo(() => {
    const map = new Map<string, ChecklistItem[]>();
    items.forEach((item) => {
      const list = map.get(item.category) ?? [];
      list.push(item);
      map.set(item.category, list);
    });
    const keys = Array.from(map.keys()).sort((a, b) => {
      const ai = CATEGORY_ORDER.indexOf(a);
      const bi = CATEGORY_ORDER.indexOf(b);
      return (ai === -1 ? 99 : ai) - (bi === -1 ? 99 : bi);
    });
    return keys.map((key) => ({ category: key, items: map.get(key) ?? [] }));
  }, [items]);

  if (items.length === 0) {
    return <EmptyState title="No checklist items yet">Upload a protocol to build the site checklist.</EmptyState>;
  }

  return (
    <div className="checklist-wrap">
      <div className="checklist-head">
        <div>
          <strong>Site checklist</strong>
          <p className="muted" style={{ margin: "2px 0 0", fontSize: "0.82rem" }}>
            {done} of {items.length} tasks done. Tick a task to save it and write an audit event.
          </p>
        </div>
        <div className="checklist-progress">
          <div className="coverage-bar-head">
            <span>Progress</span>
            <span>{formatPercent(progress)}</span>
          </div>
          <Meter value={progress} tone="lime" />
        </div>
      </div>

      {groups.map((group) => (
        <div key={group.category} className="checklist-group">
          <h3 className="checklist-group-title">
            {titleCase(group.category)} tasks <span>{group.items.length} items</span>
          </h3>
          {group.items.map((item) => {
            const isDone = item.status === "done";
            const isBusy = busy === `check-${item.id}`;
            const priorityTone =
              item.priority === "high" ? "clay" : item.priority === "medium" ? "amber" : "muted";
            return (
              <article key={item.id} className={`check-item ${isDone ? "check-item-done" : ""}`.trim()}>
                <button
                  type="button"
                  className="check-toggle"
                  aria-pressed={isDone}
                  aria-label={isDone ? `Mark “${item.title}” as open` : `Mark “${item.title}” as done`}
                  onClick={() => onToggle(item)}
                  disabled={isBusy}
                >
                  ✓
                </button>
                <div>
                  <h4 className="check-item-title">{item.title}</h4>
                  <p className="check-item-desc">{item.description}</p>
                  <div className="check-item-meta">
                    <span className="mini-chip">
                      <strong>Owner</strong> {item.owner_role}
                    </span>
                    <span className="mini-chip">
                      <strong>When</strong> {item.timing}
                    </span>
                    <Stamp tone={priorityTone}>{item.priority}</Stamp>
                    <span className="mini-chip">{item.source_code}</span>
                    {isDone ? <Stamp tone="moss">Done</Stamp> : null}
                  </div>
                  <div style={{ marginTop: 8 }}>
                    <CitationCard
                      citation={{ page: item.page, quote: item.quote }}
                      compact
                    />
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      ))}
    </div>
  );
}

/* ==========================================================================
   Patients
   ========================================================================== */

function PatientsTab({
  protocol,
  busy,
  onScreen,
}: {
  protocol: ProtocolDetail;
  busy: string | null;
  onScreen: () => void;
}) {
  const rows = protocol.patients;
  const screened = rows.filter((row) => row.screening);
  const eligible = screened.filter((row) => row.screening?.status === "eligible").length;
  const ineligible = screened.filter((row) => row.screening?.status === "ineligible").length;
  const review = screened.filter((row) => row.screening?.status === "needs_review").length;
  const notScreened = rows.length - screened.length;

  return (
    <div>
      <div className="patient-toolbar">
        <div>
          <p>
            <strong>Synthetic patients only.</strong> No real patient data. Each check below comes from a
            rule in the active protocol version.
          </p>
          <div className="chip-row" style={{ marginTop: 8 }}>
            <span className="mini-chip mini-chip-moss">
              <strong>{eligible}</strong> eligible
            </span>
            <span className="mini-chip mini-chip-clay">
              <strong>{ineligible}</strong> ineligible
            </span>
            <span className="mini-chip mini-chip-amber">
              <strong>{review}</strong> need review
            </span>
            <span className="mini-chip">
              <strong>{notScreened}</strong> not screened
            </span>
          </div>
        </div>
        <button type="button" className="btn btn-clay" onClick={onScreen} disabled={busy !== null}>
          {busy === "screen" ? "Screening…" : screened.length > 0 ? "Re-screen all patients" : "Screen all patients"}
        </button>
      </div>

      {screened.length === 0 ? (
        <Notice tone="amber" title="No screening results yet">
          Press “Screen all patients” to compare the {rows.length} synthetic patients against every
          eligibility rule on this version. Rules without a machine check go to a human reviewer.
        </Notice>
      ) : (
        <div className="patient-list">
          {rows.map((row) => {
            const screening = row.screening;
            return (
              <details key={row.patient.id} className="patient-card">
                <summary>
                  <span className="patient-code">{row.patient.subject_code}</span>
                  <span className="patient-summary-text">
                    <strong>{row.patient.summary}</strong>
                    <small>
                      {row.patient.age} years · {row.patient.sex} ·{" "}
                      {screening ? truncate(screening.summary, 110) : "Not screened yet"}
                    </small>
                  </span>
                  <span className="patient-status-cell">
                    {screening ? (
                      <>
                        <Confidence value={screening.confidence} />
                        <PatientStatusStamp status={screening.status} />
                      </>
                    ) : (
                      <Stamp tone="muted">Not screened</Stamp>
                    )}
                  </span>
                </summary>

                <div className="patient-body">
                  {screening ? (
                    <>
                      <div className="patient-body-head">
                        <p>{screening.summary}</p>
                        <span className="mono muted">
                          Run {formatDate(screening.created_at)} · {screening.checks.length} checks
                        </span>
                      </div>
                      <div className="checks-table">
                        {screening.checks.map((check) => (
                          <div
                            key={`${screening.id}-${check.rule_id}`}
                            className={`check-row ${check.result === "fail" ? "check-row-fail" : check.result === "uncertain" ? "check-row-uncertain" : ""}`.trim()}
                          >
                            <div className="check-row-code">
                              <span>{check.code}</span>
                              <span className="rule-type-tag">{check.type}</span>
                            </div>
                            <div className="check-row-main">
                              <p>{check.text}</p>
                              <p className="check-row-rationale">{check.rationale}</p>
                              <div className="check-row-cite">
                                <CitationCard citation={check.citation} compact />
                              </div>
                            </div>
                            <div className="check-row-result">
                              <Stamp tone={check.result === "pass" ? "moss" : check.result === "fail" ? "clay" : "amber"}>
                                {check.result === "uncertain" ? "needs review" : check.result}
                              </Stamp>
                              <Confidence value={check.confidence} showNumber={false} />
                            </div>
                          </div>
                        ))}
                      </div>
                    </>
                  ) : (
                    <p className="muted" style={{ margin: "12px 0 0", fontSize: "0.86rem" }}>
                      This synthetic patient has not been screened against the active version yet.
                    </p>
                  )}
                </div>
              </details>
            );
          })}
        </div>
      )}
    </div>
  );
}

/* ==========================================================================
   Reviews
   ========================================================================== */

function ReviewsTab({
  reviews,
  protocol,
  busy,
  reviewerName,
  setReviewerName,
  notes,
  setNote,
  onResolve,
}: {
  reviews: ReviewItem[];
  protocol: ProtocolDetail;
  busy: string | null;
  reviewerName: string;
  setReviewerName: (value: string) => void;
  notes: Record<number, string>;
  setNote: (reviewId: number, value: string) => void;
  onResolve: (review: ReviewItem, decision: "accept" | "reject") => void;
}) {
  const [filter, setFilter] = useState<"open" | "resolved" | "all">("open");
  const open = reviews.filter((review) => review.status === "open");
  const resolved = reviews.filter((review) => review.status === "resolved");
  const visible = filter === "all" ? reviews : reviews.filter((review) => review.status === filter);

  const kindLabel: Record<string, string> = {
    rule: "Rule review",
    screening: "Screening review",
    answer: "Answer review",
  };

  return (
    <div>
      <div className="review-toolbar">
        <div className="row-wrap" role="group" aria-label="Filter reviews">
          {(["open", "resolved", "all"] as const).map((key) => {
            const count = key === "open" ? open.length : key === "resolved" ? resolved.length : reviews.length;
            return (
              <button
                key={key}
                type="button"
                className={`chip-btn ${filter === key ? "chip-btn-active" : ""}`.trim()}
                onClick={() => setFilter(key)}
                aria-pressed={filter === key}
              >
                {key} <small>{count}</small>
              </button>
            );
          })}
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 4, minWidth: 210 }}>
          <label className="field-label" htmlFor="reviewer-name">
            Reviewer name
          </label>
          <input
            id="reviewer-name"
            className="text-input"
            value={reviewerName}
            onChange={(event) => setReviewerName(event.target.value)}
            placeholder="Type a reviewer name"
          />
        </div>
      </div>

      <p className="muted" style={{ fontSize: "0.82rem", marginBottom: 14 }}>
        Showing reviews for version <strong>{protocol.active_version.version_label}</strong>. Low confidence
        rules and uncertain screenings stop here until a named person decides. Every decision is logged.
      </p>

      {visible.length === 0 ? (
        <EmptyState title={filter === "open" ? "No open reviews" : "No reviews in this view"}>
          {filter === "open"
            ? "Nothing needs a human on this version right now. Low confidence items will appear here after upload or screening."
            : "Switch the filter to see other reviews."}
        </EmptyState>
      ) : (
        <div className="review-list">
          {visible.map((review) => {
            const isBusy = busy === `review-${review.id}`;
            return (
              <article
                key={review.id}
                className={`review-card ${review.status === "resolved" ? "review-card-resolved" : ""}`.trim()}
              >
                <div className="review-head">
                  <div className="row-wrap">
                    <Stamp tone={review.kind === "rule" ? "amber" : review.kind === "screening" ? "clay" : "teal"}>
                      {kindLabel[review.kind] ?? review.kind}
                    </Stamp>
                    <StatusStamp status={review.status} />
                    <span className="mono muted">Review #{review.id}</span>
                  </div>
                  <Confidence value={review.confidence} />
                </div>
                <h3 className="review-title">{review.title}</h3>
                <p className="review-reason">{review.reason}</p>
                <span className="mono muted">
                  Flagged {formatDate(review.created_at)} · version {protocol.active_version.version_label}
                </span>

                {review.status === "open" ? (
                  <div className="review-form">
                    <div className="review-form-fields">
                      <label className="field-label" htmlFor={`note-${review.id}`}>
                        Decision note (optional)
                      </label>
                      <textarea
                        id={`note-${review.id}`}
                        className="text-area"
                        placeholder="Example: Investigator confirmed adherence is likely."
                        value={notes[review.id] ?? ""}
                        onChange={(event) => setNote(review.id, event.target.value)}
                        rows={3}
                      />
                      <span className="mono muted">Saved with the reviewer name and decision.</span>
                    </div>
                    <div className="review-form-fields" style={{ justifyContent: "flex-end" }}>
                      <p className="muted" style={{ margin: 0, fontSize: "0.82rem" }}>
                        <strong>Accept</strong> confirms the rule or marks the screening eligible.{" "}
                        <strong>Reject</strong> keeps a rule blocked or marks the screening ineligible.
                      </p>
                      <div className="review-form-actions">
                        <button
                          type="button"
                          className="btn btn-primary"
                          onClick={() => onResolve(review, "accept")}
                          disabled={isBusy}
                        >
                          {isBusy ? "Saving…" : "Accept and resolve"}
                        </button>
                        <button
                          type="button"
                          className="btn btn-outline"
                          onClick={() => onResolve(review, "reject")}
                          disabled={isBusy}
                        >
                          Reject
                        </button>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="review-resolved-line">
                    <span>
                      <strong>Decision:</strong> {review.decision ?? "n/a"}
                    </span>
                    <span>
                      <strong>Reviewer:</strong> {review.reviewer ?? "n/a"}
                    </span>
                    <span>
                      <strong>Resolved:</strong> {formatDate(review.resolved_at)}
                    </span>
                    {review.note ? (
                      <span>
                        <strong>Note:</strong> {review.note}
                      </span>
                    ) : null}
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}

/* ==========================================================================
   Amendments
   ========================================================================== */

function AmendmentsTab({
  protocol,
  amendmentFile,
  inputRef,
  busy,
  onInput,
  onUseSample,
  onUpload,
  onClear,
}: {
  protocol: ProtocolDetail;
  amendmentFile: File | null;
  inputRef: RefObject<HTMLInputElement | null>;
  busy: string | null;
  onInput: (event: ChangeEvent<HTMLInputElement>) => void;
  onUseSample: () => void;
  onUpload: () => void;
  onClear: () => void;
}) {
  const latest: Amendment | null = protocol.latest_amendment;
  const changes = latest?.changes ?? [];

  return (
    <div className="amend-grid">
      <aside className="upload-mini">
        <h3>Upload an amendment</h3>
        <p>
          Drop in a synthetic amended PDF. ProtocolPilot extracts the new rules, matches them to the current
          version, and lists each added, removed, or changed rule with page citations.
        </p>
        <input
          ref={inputRef}
          id="amendment-file-input"
          type="file"
          accept="application/pdf,.pdf"
          onChange={onInput}
          style={{ display: "none" }}
        />
        <div className="file-drop-mini">
          <span>{amendmentFile ? truncate(amendmentFile.name, 34) : "No amendment file selected"}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => inputRef.current?.click()}>
            Choose PDF
          </button>
        </div>
        <div className="upload-sample-row">
          <button type="button" className="btn btn-outline btn-sm" onClick={onUseSample}>
            Use sample HT-601 amendment <span className="arrow">↓</span>
          </button>
        </div>
        <div className="upload-actions">
          <button
            type="button"
            className="btn btn-clay"
            onClick={onUpload}
            disabled={!amendmentFile || busy !== null}
          >
            {busy === "amend" ? "Extracting and diffing…" : "Compare amendment"}
            {busy !== "amend" ? <span className="arrow">↗</span> : null}
          </button>
          {amendmentFile ? (
            <button type="button" className="btn btn-ghost btn-sm" onClick={onClear} disabled={busy !== null}>
              Clear
            </button>
          ) : null}
        </div>
        <p className="upload-hint">
          The active version switches only after extraction succeeds. A failed upload leaves the current
          version untouched.
        </p>
        <Notice tone="ink">
          <strong>Demo tip:</strong> open a base protocol such as a fresh HT-601 upload, then compare its
          v2.0 amendment to watch 8 changes appear and screening reset for the new version.
        </Notice>
      </aside>

      <div>
        {latest ? (
          <div className="stack">
            <div className="panel-card">
              <p className="panel-kicker">Latest amendment</p>
              <h3>{latest.filename}</h3>
              <p className="muted" style={{ fontSize: "0.86rem", marginBottom: 10 }}>
                {latest.from_version.version_label} <span aria-hidden="true">→</span>{" "}
                {latest.to_version.version_label} · compared {formatDate(latest.created_at)}
              </p>
              <p style={{ margin: "0 0 10px", fontFamily: "var(--font-display)", fontSize: "1.12rem", fontWeight: 600 }}>
                {latest.summary}
              </p>
              <div className="chip-row">
                <span className="mini-chip mini-chip-moss">
                  <strong>{latest.stats.added}</strong> added
                </span>
                <span className="mini-chip mini-chip-clay">
                  <strong>{latest.stats.removed}</strong> removed
                </span>
                <span className="mini-chip mini-chip-amber">
                  <strong>{latest.stats.changed}</strong> changed
                </span>
                <span className="mini-chip">
                  <strong>{latest.stats.total}</strong> total
                </span>
              </div>
            </div>

            {changes.length === 0 ? (
              <EmptyState title="No rule changes found">
                The amendment produced the same rule set as the previous version. The version still became
                active so the audit trail stays complete.
              </EmptyState>
            ) : (
              <div className="change-list">
                {changes.map((change) => (
                  <article
                    key={change.id}
                    className={`change-card ${change.significance === "high" ? "change-card-high" : ""}`.trim()}
                  >
                    <div className="change-head">
                      <h4 className="change-title">{change.title}</h4>
                      <div className="row-wrap">
                        <StatusStamp status={change.change_type} label={titleCase(change.change_type)} />
                        <Stamp tone={change.significance === "high" ? "clay" : change.significance === "medium" ? "amber" : "muted"}>
                          {change.significance} impact
                        </Stamp>
                        <Confidence value={change.confidence} showNumber={false} />
                      </div>
                    </div>

                    <div className="diff-grid">
                      <div className="diff-side diff-old">
                        <small>Previous text {change.old_page ? `· page ${change.old_page}` : ""}</small>
                        <p>{change.old_text || "— no previous rule —"}</p>
                      </div>
                      <div className="diff-side diff-new">
                        <small>New text {change.new_page ? `· page ${change.new_page}` : ""}</small>
                        <p>{change.new_text || "— rule removed —"}</p>
                      </div>
                    </div>

                    <div className="change-meta">
                      <span className="mini-chip">{change.rule_type}</span>
                      {change.fields_changed.length > 0 ? (
                        change.fields_changed.map((field) => (
                          <span key={field} className="mini-chip mini-chip-amber">
                            {field}
                          </span>
                        ))
                      ) : (
                        <span className="mini-chip">new or removed rule</span>
                      )}
                      {change.old_quote ? (
                        <span className="mono muted">
                          Old page {change.old_page ?? "n/a"}
                        </span>
                      ) : null}
                      {change.new_quote ? (
                        <span className="mono muted">
                          New page {change.new_page ?? "n/a"}
                        </span>
                      ) : null}
                    </div>

                    {change.new_quote ? (
                      <div className="change-quote">
                        <CitationCard
                          citation={{
                            page: change.new_page ?? 1,
                            quote: change.new_quote,
                            section: "New citation",
                          }}
                          compact
                        />
                      </div>
                    ) : null}
                  </article>
                ))}
              </div>
            )}
          </div>
        ) : (
          <EmptyState title="No amendment uploaded yet">
            Choose the sample HT-601 amendment on the left to see an 8-change diff and switch to version
            2.0 Amendment 1.
          </EmptyState>
        )}
      </div>
    </div>
  );
}

/* ==========================================================================
   Agents
   ========================================================================== */

function AgentsTab({
  protocol,
  busy,
  onRun,
}: {
  protocol: ProtocolDetail;
  busy: string | null;
  onRun: () => void;
}) {
  const run: AgentRun | null = protocol.latest_agent_run;
  const hasDisagreement = run ? run.messages.some((message) => message.kind === "disagreement") : false;

  return (
    <div>
      <div className="row-between" style={{ marginBottom: 14 }}>
        <p className="muted" style={{ margin: 0, fontSize: "0.86rem" }}>
          Each message is stored with its structured payload and citations. The same history is exported to
          <strong> docs/AGENT_LOG.md</strong>.
        </p>
        <div className="row-wrap">
          <Link className="btn btn-ghost btn-sm" href="/agents">
            Meet the six agents →
          </Link>
          <button type="button" className="btn btn-primary btn-sm" onClick={onRun} disabled={busy !== null}>
            {busy === "huddle" ? "Agents talking…" : "Run a new huddle"}
          </button>
        </div>
      </div>

      {!run ? (
        <EmptyState title="No agent run for this version yet">
          Run a huddle to let the six agents review the extracted rules, citations, confidence, and QA gates.
        </EmptyState>
      ) : (
        <>
          <div className="panel-card run-summary-card">
            <div className="row-between">
              <div>
                <p className="panel-kicker">Latest huddle · {run.run_type ?? "protocol_huddle"}</p>
                <h3>{run.summary}</h3>
              </div>
              <RunStamp hasDisagreement={hasDisagreement} />
            </div>
            <div className="run-stats">
              <span className="mini-chip">
                <strong>{run.messages.length}</strong> messages
              </span>
              <span className="mini-chip">
                <strong>{formatMs(run.latency_ms)}</strong> latency
              </span>
              <span className="mini-chip">
                <strong>{formatUsd(run.cost_usd)}</strong> cost
              </span>
              <span className="mini-chip">
                <strong>{run.tokens}</strong> tokens
              </span>
              <span className="mini-chip">Run #{run.id}</span>
            </div>
          </div>

          <div className="thread">
            {run.messages.map((message) => (
              <AgentMessageCard key={message.id} message={message} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}

/* ==========================================================================
   Audit
   ========================================================================== */

function AuditTab({
  audit,
  busy,
  onExport,
}: {
  audit: AuditEvent[];
  busy: string | null;
  onExport: () => void;
}) {
  return (
    <div>
      <div className="row-between" style={{ marginBottom: 14 }}>
        <p className="muted" style={{ margin: 0, fontSize: "0.86rem" }}>
          Every upload, extraction, screening, review decision, agent message, and answer is logged. Newest
          events are first. Showing {audit.length} events.
        </p>
        <button type="button" className="btn btn-outline btn-sm" onClick={onExport} disabled={busy !== null}>
          {busy === "export" ? "Exporting…" : "Export audit JSON ↓"}
        </button>
      </div>

      {audit.length === 0 ? (
        <EmptyState title="No audit events yet">Upload or run an action on this protocol to create events.</EmptyState>
      ) : (
        <div className="audit-list">
          {audit.map((event) => (
            <div key={event.id} className="audit-row">
              <div>
                <small>{formatDate(event.created_at)}</small>
                <small>
                  #{event.id} · {event.entity_type} {event.entity_id}
                </small>
              </div>
              <div>
                <span className="audit-action">{event.action}</span>
                <small style={{ marginTop: 4 }}>{event.actor}</small>
              </div>
              <div>
                <p className="audit-summary">{event.summary}</p>
                {Object.keys(event.details ?? {}).length > 0 ? (
                  <details className="structured-details audit-details">
                    <summary>Details</summary>
                    <pre className="json-block">{JSON.stringify(event.details, null, 2)}</pre>
                  </details>
                ) : null}
                {event.citations && event.citations.length > 0 ? (
                  <details className="structured-details audit-details">
                    <summary>
                      Citations ({event.citations.length})
                    </summary>
                    <div className="stack" style={{ marginTop: 6 }}>
                      {event.citations.slice(0, 3).map((citation, index) => (
                        <CitationCard key={`${event.id}-cite-${index}`} citation={citation} compact />
                      ))}
                    </div>
                  </details>
                ) : null}
              </div>
              <Confidence value={event.confidence} showNumber={false} />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/* ==========================================================================
   Ask
   ========================================================================== */

function AskTab({
  question,
  setQuestion,
  answer,
  busy,
  onAsk,
}: {
  question: string;
  setQuestion: (value: string) => void;
  answer: AskResponse | null;
  busy: string | null;
  onAsk: (value?: string) => void;
}) {
  return (
    <div className="ask-layout">
      <div className="ask-card">
        <p className="panel-kicker">Grounded answers</p>
        <h3 style={{ margin: "0 0 8px", fontFamily: "var(--font-display)", fontSize: "1.45rem", fontWeight: 600 }}>
          Ask the protocol a question.
        </h3>
        <p className="muted" style={{ fontSize: "0.88rem", marginBottom: 14 }}>
          Answers come only from the active version of this protocol. Every answer shows its page and quote,
          or says plainly that no clear answer was found.
        </p>

        <form
          className="ask-form"
          onSubmit={(event) => {
            event.preventDefault();
            if (busy !== "ask") onAsk();
          }}
        >
          <input
            className="text-input"
            aria-label="Question about the protocol"
            placeholder="What is the HbA1c range?"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            maxLength={400}
          />
          <button type="submit" className="btn btn-primary" disabled={busy === "ask"}>
            {busy === "ask" ? "Reading…" : "Ask"} <span className="arrow">↗</span>
          </button>
        </form>

        <div className="suggestion-row" aria-label="Suggested questions">
          {ASK_SUGGESTIONS.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              className="suggestion-btn"
              onClick={() => onAsk(suggestion)}
              disabled={busy === "ask"}
            >
              {suggestion}
            </button>
          ))}
        </div>

        {answer ? (
          <div className="answer-block" aria-live="polite">
            <div className="row-wrap" style={{ marginBottom: 8 }}>
              <Stamp tone={answer.found ? "moss" : "amber"}>
                {answer.found ? "Answer found" : "Not found"}
              </Stamp>
              <Confidence value={answer.confidence} />
              <span className="mono muted">{formatMs(answer.latency_ms)}</span>
            </div>
            <p className="answer-text">{answer.answer}</p>
            {answer.citations.length > 0 ? (
              <div className="answer-citations">
                {answer.citations.map((citation, index) => (
                  <CitationCard key={`${citation.page}-${index}`} citation={citation} />
                ))}
              </div>
            ) : (
              <Notice tone="amber" title="No clear source">
                No sentence in the active version clearly answers that question, so ProtocolPilot refuses to
                guess. The refusal is logged as answer_not_found in the audit trail.
              </Notice>
            )}
          </div>
        ) : (
          <p className="muted" style={{ margin: 0, fontSize: "0.84rem" }}>
            Try a suggested question above, or ask about visits, eligibility, safety, or data rules.
          </p>
        )}
      </div>

      <aside className="ask-side">
        <div className="panel-card">
          <p className="panel-kicker">How retrieval works</p>
          <h3>Hybrid search, then a strict gate.</h3>
          <p>
            Protocol text is split into page chunks. Each chunk is scored with hashing vector similarity
            plus word overlap and a small synonym map. The best matching sentence is returned with its page
            and quote.
          </p>
        </div>
        <div className="panel-card panel-card-dark">
          <p className="panel-kicker">Honest refusal</p>
          <h3>No source, no answer.</h3>
          <p>
            Ask about something the protocol does not cover, such as cash reimbursement. The answer is a
            clear “not found” with no citation, and the refusal is logged.
          </p>
        </div>
      </aside>
    </div>
  );
}
