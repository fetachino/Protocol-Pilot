"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState, type ChangeEvent, type DragEvent } from "react";

import DemoVideo from "@/components/DemoVideo";
import { AgentBadge, Meter, Notice, SectionLabel, Stamp } from "@/components/ui";
import {
  assetUrl,
  getDashboard,
  loadSamplePdf,
  resetDemo,
  uploadProtocol,
} from "@/lib/api";
import { AGENT_META, AGENT_ORDER, SAMPLE_FILES, agentMeta } from "@/lib/agents";
import { formatMs, formatPercent, formatUsd, pluralize } from "@/lib/format";
import type { AgentMessage, DashboardData } from "@/lib/types";
import { useApiReconnect } from "@/lib/useApiReconnect";

const PREVIEW_KINDS = ["disagreement", "fix", "approval"];

function pickPreviewMessages(messages: AgentMessage[]): AgentMessage[] {
  const interesting = messages.filter((message) => PREVIEW_KINDS.includes(message.kind));
  if (interesting.length >= 3) return interesting.slice(-3);
  return messages.slice(-3);
}

function scrollToUpload(): void {
  const panel = document.getElementById("upload");
  panel?.scrollIntoView({ behavior: "smooth", block: "start" });
  window.setTimeout(() => document.getElementById("protocol-file-input")?.focus(), 350);
}

export default function DashboardPage() {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadNote, setUploadNote] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);

  async function refreshDashboard(): Promise<void> {
    try {
      const data = await getDashboard();
      setDashboard(data);
      setLoadError(null);
    } catch (error) {
      setLoadError(error instanceof Error ? error.message : "Could not load the dashboard.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let cancelled = false;
    getDashboard()
      .then((data) => {
        if (cancelled) return;
        setDashboard(data);
        setLoadError(null);
      })
      .catch((error: unknown) => {
        if (!cancelled) setLoadError(error instanceof Error ? error.message : "Could not load the dashboard.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // If the page first loaded snapshot data, load the live data when the API wakes.
  useApiReconnect(() => {
    void refreshDashboard();
  });

  const stats = dashboard?.stats;
  const evaluation = dashboard?.evaluation;
  const previewMessages = useMemo(
    () => pickPreviewMessages(dashboard?.latest_messages ?? []),
    [dashboard?.latest_messages],
  );

  function chooseFile(next: File | null): void {
    setUploadError(null);
    setUploadNote(null);
    if (!next) {
      setFile(null);
      return;
    }
    if (!next.name.toLowerCase().endsWith(".pdf")) {
      setUploadError("Please pick a PDF file. Other file types are rejected by the API.");
      setFile(null);
      return;
    }
    if (next.size > 20 * 1024 * 1024) {
      setUploadError("That file is larger than 20 MB. Please pick a smaller protocol PDF.");
      setFile(null);
      return;
    }
    setFile(next);
  }

  function onInputChange(event: ChangeEvent<HTMLInputElement>): void {
    chooseFile(event.target.files?.[0] ?? null);
  }

  function onDrop(event: DragEvent<HTMLButtonElement>): void {
    event.preventDefault();
    setDragActive(false);
    chooseFile(event.dataTransfer.files?.[0] ?? null);
  }

  async function extractProtocol(): Promise<void> {
    if (!file) {
      setUploadError("Pick a protocol PDF first.");
      return;
    }
    setUploading(true);
    setUploadError(null);
    setUploadNote(null);
    try {
      const protocol = await uploadProtocol(file);
      router.push(`/protocols/${protocol.id}`);
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : "The upload failed.");
      setUploading(false);
    }
  }

  async function handleUseSample(): Promise<void> {
    setUploadError(null);
    setUploadNote(null);
    try {
      const sample = await loadSamplePdf(SAMPLE_FILES.base);
      chooseFile(sample);
      setUploadNote("Synthetic sample loaded. Press “Upload and extract” to run the full pipeline.");
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : "Could not load the sample PDF.");
    }
  }

  async function handleReset(): Promise<void> {
    const ok = window.confirm(
      "Reset the synthetic demo? This removes extra uploads and re-seeds the four bundled synthetic protocols.",
    );
    if (!ok) return;
    setResetting(true);
    setUploadError(null);
    try {
      await resetDemo();
      await refreshDashboard();
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : "Reset failed.");
    } finally {
      setResetting(false);
    }
  }

  if (loading) {
    return (
      <div className="loading-panel" role="status">
        <span className="loading-plane" aria-hidden="true" />
        <span>Warming up the flight deck…</span>
      </div>
    );
  }

  if (loadError && !dashboard) {
    return (
      <div className="stack">
        <Notice tone="clay" title="Dashboard could not load">
          {loadError}
        </Notice>
        <div>
          <button type="button" className="btn btn-primary" onClick={() => void refreshDashboard()}>
            Try again
          </button>
        </div>
      </div>
    );
  }

  const protocolList = dashboard?.recent_protocols ?? [];

  return (
    <div>
      {/* Hero */}
      <section className="hero" aria-labelledby="home-title">
        <div className="hero-copy">
          <p className="eyebrow">Clinical trial operations · Synthetic demo</p>
          <h1 id="home-title" className="display hero-title">
            <span className="hero-line">Protocols read.</span>
            <span className="hero-line">
              Risks <em>flagged.</em>
            </span>
            <span className="hero-line">Sites ready.</span>
          </h1>
          <p className="hero-sub">
            ProtocolPilot reads a clinical trial protocol PDF, pulls out every eligibility rule, visit,
            endpoint, and safety rule with a page citation, then turns it into a site checklist, synthetic
            patient screening, and an audit trail you can inspect.
          </p>
          <div className="hero-actions">
            <button type="button" className="btn btn-primary" onClick={scrollToUpload}>
              Upload a protocol <span className="arrow">↘</span>
            </button>
            <a className="btn btn-outline" href="#demo-video">
              Watch the demo <span className="arrow">▸</span>
            </a>
            <Link className="btn btn-outline" href="/protocols/1">
              Open demo protocol <span className="arrow">→</span>
            </Link>
          </div>
          <ul className="hero-notes">
            <li>6 agents in one huddle</li>
            <li>Every fact cites a page</li>
            <li>Humans review low confidence items</li>
          </ul>
        </div>

        <aside className="boarding-pass" aria-label="How ProtocolPilot works">
          <div className="boarding-pass-top">
            <div>
              <p className="boarding-pass-kicker">Boarding pass · No real patients</p>
              <p className="boarding-pass-title">From long PDF to site-ready plan.</p>
            </div>
            <span className="boarding-pass-seal">
              Human
              <br />
              in the
              <br />
              loop
            </span>
          </div>

          <div className="boarding-pass-route">
            <div className="route-point">
              <small>From</small>
              <strong>Protocol PDF</strong>
            </div>
            <span className="route-plane" aria-hidden="true">
              ↗
            </span>
            <div className="route-point route-point-right">
              <small>To</small>
              <strong>Cited site work</strong>
            </div>
          </div>

          <div className="boarding-pass-stub">
            <div>
              <small>Rules</small>
              <strong>{stats?.rules ?? "—"}</strong>
            </div>
            <div>
              <small>Open gates</small>
              <strong>{stats?.open_reviews ?? "—"}</strong>
            </div>
            <div>
              <small>Synthetic people</small>
              <strong>{stats?.patients ?? "—"}</strong>
            </div>
            <div>
              <small>Docs evaluated</small>
              <strong>{evaluation ? 8 : "—"}</strong>
            </div>
          </div>

          <p className="boarding-pass-foot">
            Every rule keeps its page and quote. Rules that need judgment stop at a human gate instead of
            being guessed. All data here is synthetic.
          </p>
        </aside>
      </section>

      {/* Upload */}
      <section id="upload" className="upload-panel" aria-labelledby="upload-title">
        <SectionLabel index="01">Load a protocol</SectionLabel>
        <div className="section-head">
          <div>
            <h2 id="upload-title">Drop in a protocol PDF.</h2>
          </div>
          <p>
            The pipeline extracts rules, builds the search index, creates a site checklist, runs the
            six-agent huddle, and saves an audit event at each step. Use synthetic PDFs only.
          </p>
        </div>

        <input
          ref={inputRef}
          id="protocol-file-input"
          type="file"
          accept="application/pdf,.pdf"
          onChange={onInputChange}
          style={{ display: "none" }}
          tabIndex={-1}
        />
        <div className="upload-panel-grid">
          <button
            type="button"
            className={`dropzone ${dragActive ? "dropzone-active" : ""}`.trim()}
            onClick={() => inputRef.current?.click()}
            onDragOver={(event) => {
              event.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={onDrop}
            aria-describedby="dropzone-hint"
          >
            <span className="dropzone-icon" aria-hidden="true">
              ↑
            </span>
            <span className="dropzone-title">
              {file ? "Ready to extract" : "Choose a PDF or drop it here"}
            </span>
            <span className="dropzone-hint" id="dropzone-hint">
              PDF only, up to 20 MB. Image-only pages use OCR. If no text can be read, the upload is
              rejected with a clear message.
            </span>
            {file ? (
              <span className="dropzone-file">
                {file.name} · {Math.max(1, Math.round(file.size / 1024))} KB
              </span>
            ) : null}
          </button>

          <div className="upload-side">
            <h3>No synthetic PDF handy?</h3>
            <p>
              Load the bundled HT-601 sample. It is a made-up COPD protocol with 6 visits, clear rules, and
              a ready-made amendment for the next step.
            </p>
            <div className="upload-sample-row">
              <button type="button" className="btn btn-outline btn-sm" onClick={() => void handleUseSample()}>
                Use sample HT-601 <span className="arrow">↓</span>
              </button>
              <a
                className="btn btn-ghost btn-sm"
                href={assetUrl(`samples/${SAMPLE_FILES.base}`)}
                download
              >
                Download PDF
              </a>
            </div>
            <div className="upload-actions">
              <button
                type="button"
                className="btn btn-clay"
                onClick={() => void extractProtocol()}
                disabled={!file || uploading}
              >
                {uploading ? "Extracting and huddling…" : "Upload and extract"}
                {!uploading ? <span className="arrow">↗</span> : null}
              </button>
              {file ? (
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => chooseFile(null)}
                  disabled={uploading}
                >
                  Clear
                </button>
              ) : null}
            </div>
            <p className="upload-hint">PDF only · 20 MB max · synthetic data only · no PHI</p>
            {uploadNote ? <Notice tone="moss">{uploadNote}</Notice> : null}
            {uploadError ? (
              <Notice tone="clay" title="Upload problem">
                {uploadError}
              </Notice>
            ) : null}
          </div>
        </div>
      </section>

      {/* Stats */}
      <section className="stat-band" aria-label="Demo at a glance">
        <div className="stat-cell">
          <span className="stat-number">{stats?.protocols ?? 0}</span>
          <span className="stat-label">Protocols on the shelf</span>
          <span className="stat-note">Each with a current version</span>
        </div>
        <div className="stat-cell">
          <span className="stat-number">{stats?.rules ?? 0}</span>
          <span className="stat-label">Cited rules in play</span>
          <span className="stat-note">Eligibility, visits, endpoints, safety, data</span>
        </div>
        <div className="stat-cell">
          <span className="stat-number">
            <em>{stats?.open_reviews ?? 0}</em>
          </span>
          <span className="stat-label">Open human gates</span>
          <span className="stat-note">Low confidence items waiting for a person</span>
        </div>
        <div className="stat-cell">
          <span className="stat-number">{stats?.patients ?? 0}</span>
          <span className="stat-label">Synthetic patients</span>
          <span className="stat-note">Made-up people for safe testing</span>
        </div>
      </section>

      {/* Protocol shelf */}
      <section aria-labelledby="shelf-title">
        <SectionLabel index="02">Protocol shelf</SectionLabel>
        <div className="section-head">
          <h2 id="shelf-title">Active protocols, ready to inspect.</h2>
          <div className="row-wrap">
            <p>Open a protocol to see rules, checklist, screening, amendments, agents, and audit.</p>
            <button
              type="button"
              className="section-head-link"
              onClick={() => void handleReset()}
              disabled={resetting}
              style={{ background: "none", border: 0, padding: 0 }}
            >
              {resetting ? "Resetting…" : "Reset synthetic demo"}
            </button>
          </div>
        </div>

        {protocolList.length === 0 ? (
          <Notice title="No protocols yet">Upload a synthetic protocol above to start.</Notice>
        ) : (
          <div className="protocol-grid">
            {protocolList.map((protocol) => {
              const done = Math.max(0, protocol.counts.checklist_total - protocol.counts.checklist_open);
              const checklistProgress =
                protocol.counts.checklist_total > 0 ? done / protocol.counts.checklist_total : 0;
              const openReviews = protocol.counts.open_reviews;
              return (
                <Link
                  key={protocol.id}
                  href={`/protocols/${protocol.id}`}
                  className="protocol-card"
                  aria-label={`Open ${protocol.protocol_number} ${protocol.version_label}`}
                >
                  <div className="protocol-card-top">
                    <span className="protocol-number">
                      {protocol.protocol_number}
                      <span>{protocol.phase}</span>
                    </span>
                    <Stamp tone={protocol.version_label.startsWith("2") ? "clay" : "ink"}>
                      v{protocol.version_label}
                    </Stamp>
                  </div>
                  <h3 className="protocol-title">{protocol.title}</h3>
                  <p className="protocol-meta">
                    <span>
                      <strong>{protocol.indication}</strong>
                    </span>
                    <span>{protocol.sponsor}</span>
                  </p>
                  <div className="chip-row">
                    <span className="mini-chip">
                      <strong>{protocol.counts.rules_total}</strong> rules
                    </span>
                    <span className="mini-chip">
                      <strong>{protocol.counts.visits}</strong> visits
                    </span>
                    <span className="mini-chip">
                      <strong>{protocol.counts.changes}</strong>{" "}
                      {pluralize(protocol.counts.changes, "change")}
                    </span>
                    <span className="mini-chip">
                      <strong>{protocol.counts.eligible}</strong> eligible
                    </span>
                    <span className="mini-chip">
                      <strong>{protocol.counts.ineligible}</strong> ineligible
                    </span>
                  </div>
                  <div className="protocol-meter-row">
                    <div>
                      <small>Citation coverage</small>
                      <Meter value={protocol.counts.citation_coverage} tone="moss" />
                    </div>
                    <div>
                      <small>
                        Checklist · {done}/{protocol.counts.checklist_total} done
                      </small>
                      <Meter value={checklistProgress} tone="lime" />
                    </div>
                  </div>
                  <div className="protocol-card-foot">
                    {openReviews > 0 ? (
                      <Stamp tone="amber">
                        {openReviews} {pluralize(openReviews, "review")} need a human
                      </Stamp>
                    ) : (
                      <Stamp tone="moss">No open reviews</Stamp>
                    )}
                    <span className="protocol-open">Open workspace →</span>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </section>

      {/* Agent huddle preview */}
      <section aria-labelledby="huddle-title">
        <SectionLabel index="03">The huddle</SectionLabel>
        <div className="section-head">
          <div>
            <h2 id="huddle-title">Six agents. One shared flight plan.</h2>
          </div>
          <div className="row-wrap">
            <p>They talk in short structured messages. When QA disagrees, the fix is shown too.</p>
            <Link className="section-head-link" href="/agents">
              Meet the crew →
            </Link>
          </div>
        </div>

        <div className="huddle-grid">
          <div className="agent-roster-strip">
            {AGENT_ORDER.map((key) => {
              const fromRoster = dashboard?.agents.find((agent) => agent.key === key);
              const meta = fromRoster ?? AGENT_META[key];
              return (
                <div key={key} className="agent-token">
                  <span className={`agent-orb agent-${meta?.color ?? agentMeta(key).color}`} aria-hidden="true">
                    {meta?.short_name ?? agentMeta(key).short_name}
                  </span>
                  <span className="agent-token-text">
                    <strong>{meta?.name ?? agentMeta(key).name}</strong>
                    <small>{meta?.focus ?? agentMeta(key).focus}</small>
                  </span>
                </div>
              );
            })}
          </div>

          <div className="ticket huddle-preview">
            <div className="huddle-preview-head">
              <h3>
                {dashboard?.latest_run ? "Latest huddle transcript" : "Agent huddle"}
              </h3>
              <Stamp tone={dashboard?.latest_run?.messages.some((m) => m.kind === "disagreement") ? "amber" : "moss"}>
                {dashboard?.latest_run
                  ? dashboard.latest_run.messages.some((m) => m.kind === "disagreement")
                    ? "QA raised a gate"
                    : "Clean approval"
                  : "Waiting for a run"}
              </Stamp>
            </div>
            {dashboard?.latest_run ? (
              <p className="lede" style={{ fontSize: "0.86rem", marginBottom: 10 }}>
                {dashboard.latest_run.summary}
              </p>
            ) : null}
            {previewMessages.length === 0 ? (
              <p className="muted">Run a protocol upload to see the agents talk.</p>
            ) : (
              previewMessages.map((message) => (
                <div key={message.id} className="message-preview">
                  <AgentBadge agentKey={message.from_agent} size="sm" showName={false} />
                  <div>
                    <div className="message-preview-meta">
                      <span>{agentMeta(message.from_agent).short_name}</span>
                      <span className="arrow">→</span>
                      <span>{agentMeta(message.to_agent).short_name}</span>
                      <span className={`kind-chip kind-${message.kind}`}>{message.kind}</span>
                    </div>
                    <p className="message-preview-subject">{message.subject}</p>
                    <p className="message-preview-body">{message.body}</p>
                  </div>
                </div>
              ))
            )}
            <div style={{ marginTop: 12 }}>
              <Link className="btn btn-ghost btn-sm" href="/agents">
                Read the full agent log <span className="arrow">→</span>
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Evidence */}
      <section className="dark-card evidence-band" aria-labelledby="evidence-title">
        <SectionLabel index="04">Evidence</SectionLabel>
        <div className="section-head">
          <div>
            <h2 id="evidence-title">Proof, not promises.</h2>
          </div>
          <div className="row-wrap">
            <p>Scored on a labeled synthetic dataset of 8 PDFs, 4 amendments, and 12 patients.</p>
            <Link className="section-head-link" href="/about#evaluation">
              Full evaluation →
            </Link>
          </div>
        </div>
        {evaluation ? (
          <>
            <div className="evidence-grid">
              <div className="evidence-cell">
                <strong>{formatPercent(evaluation.eligibility_accuracy)}</strong>
                <span>Eligibility accuracy</span>
              </div>
              <div className="evidence-cell">
                <strong>{formatPercent(evaluation.citation_accuracy)}</strong>
                <span>Citation accuracy</span>
              </div>
              <div className="evidence-cell">
                <strong>{formatPercent(evaluation.visit_accuracy)}</strong>
                <span>Visit schedule accuracy</span>
              </div>
              <div className="evidence-cell">
                <strong>{formatPercent(evaluation.amendment_change_f1)}</strong>
                <span>Amendment change F1</span>
              </div>
            </div>
            <p className="evidence-foot">
              <span>
                Median pipeline latency: <strong>{formatMs(evaluation.median_latency_ms)}</strong>
              </span>
              <span>
                Cost per document: <strong>{formatUsd(evaluation.cost_per_document_usd)}</strong>
              </span>
              <span>
                Test pass rate: <strong>{formatPercent(evaluation.test_pass_rate)}</strong>
              </span>
              <span>
                Coverage: <strong>{formatPercent(evaluation.test_coverage, 1)}</strong>
              </span>
            </p>
          </>
        ) : (
          <p className="evidence-foot">
            The evaluation report has not been generated yet. Run{" "}
            <code>python scripts/run_eval.py</code> in the backend folder.
          </p>
        )}
      </section>

      {/* Video */}
      <section id="demo-video" className="video-card" aria-labelledby="demo-title">
        <div>
          <SectionLabel>Watch</SectionLabel>
          <h2 id="demo-title">A two-minute walk through the live app.</h2>
          <p>
            Watch a protocol upload, the agent huddle, the site checklist, synthetic patient screening, an
            amendment change, the audit trail, and the metrics. Narration in simple English, with a click
            ring on every action.
          </p>
          <div className="row-wrap">
            <Link className="btn btn-primary" href="/protocols/1">
              Try the live flow <span className="arrow">→</span>
            </Link>
            <a className="btn btn-outline" href={assetUrl("demo/protocolpilot-demo.mp4")} download>
              Download video <span className="arrow">↓</span>
            </a>
          </div>
        </div>
        <DemoVideo />
      </section>
    </div>
  );
}
