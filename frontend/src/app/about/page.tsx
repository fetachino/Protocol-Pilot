"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import DemoVideo from "@/components/DemoVideo";
import { LogoMark } from "@/components/Logo";
import { Notice, SectionLabel, Stamp } from "@/components/ui";
import { API_BASE, assetUrl, getEvaluation, getHealth, getMetrics } from "@/lib/api";
import { AGENT_ORDER, REPO_URL, agentMeta } from "@/lib/agents";
import { formatMs, formatPercent, formatUsd } from "@/lib/format";
import type { EvaluationReport, HealthPayload, MetricsPayload } from "@/lib/types";
import { useApiReconnect } from "@/lib/useApiReconnect";

const PALETTE = [
  { name: "Forest Ink", hex: "#132019" },
  { name: "Warm Paper", hex: "#F4EEE1" },
  { name: "Moss", hex: "#2E5B45" },
  { name: "Clay", hex: "#C65A3A" },
  { name: "Amber", hex: "#E2A53C" },
  { name: "Signal Lime", hex: "#C8E06A" },
  { name: "Teal", hex: "#2E7F78" },
];

const BRAND_STACK = [
  {
    number: "01",
    title: "Python + SQL",
    items: [
      "Python 3.12 runs the API, extraction, RAG, screening, diff engine, agents, and evaluation.",
      "SQL runs through SQLAlchemy 2 on PostgreSQL with pgvector, or SQLite for local tests.",
      "Java, Scala, and R are plus skills on the role; this build keeps the core in Python and SQL.",
    ],
  },
  {
    number: "02",
    title: "React + TypeScript",
    items: [
      "Next.js App Router with React 19 and strict TypeScript.",
      "Hand-written CSS design system: no component kit, no stock dashboard look.",
      "Vitest and Testing Library cover helpers and key UI pieces.",
    ],
  },
  {
    number: "03",
    title: "FastAPI",
    items: [
      "Typed endpoints with Pydantic v2 schemas and automatic OpenAPI docs at /docs.",
      "Demo sessions with two synthetic roles, signed tokens, role checks on writes, and per-IP rate limits.",
      "Clear errors for bad uploads: 400, 413, 422, and 404 with plain messages.",
    ],
  },
  {
    number: "04",
    title: "LangGraph + LangChain",
    items: [
      "A LangGraph StateGraph runs the six-agent huddle, including the QA fix loop.",
      "LangChain text splitters chunk protocol pages for RAG on pgvector.",
      "A deterministic hashing embedder keeps the demo reproducible at zero cost. LLM adapters plug in behind one client.",
      "MCP tool server exposes read-only protocol tools over stdio through the official MCP Python SDK.",
      "Scanned pages fall back to Tesseract OCR; text PDFs use pypdf first.",
    ],
  },
  {
    number: "05",
    title: "AWS",
    items: [
      "S3 storage adapter for uploaded PDFs (local disk is the default).",
      "Lambda event logger, ECS task definition, IAM policy, and CloudWatch log notes live in infra/aws.",
      "SQLite or PostgreSQL covers storage locally; the AWS manifests are ready to adapt, not billed in this demo.",
    ],
  },
  {
    number: "06",
    title: "Databricks + Unity Catalog",
    items: [
      "backend/scripts/export_analytics.py writes rule, screening, and evaluation tables to CSV.",
      "infra/databricks/load_unity_catalog.py loads them into Delta tables in a Unity Catalog schema.",
      "The job is a reference pipeline for governed analytics, separate from the live demo.",
    ],
  },
  {
    number: "07",
    title: "PostgreSQL, Docker, Kubernetes, GitHub Actions",
    items: [
      "PostgreSQL with pgvector (16 locally, 18 on Neon) and 384-dimension vectors; Render Key Value for the Redis-compatible event queue; worker process.",
      "Dockerfiles for API and web, docker-compose, and Kubernetes manifests in infra/k8s.",
      "GitHub Actions runs hygiene, backend tests, frontend lint/test/build, and a pgvector job. Pages hosts the static frontend.",
    ],
  },
  {
    number: "08",
    title: "LLM APIs: OpenAI, Azure OpenAI, Anthropic, Bedrock",
    items: [
      "One LLMClient covers all four providers with token counting and cost tracking.",
      "Provider packages live in backend/requirements-llm.txt. No keys exist in this repo or demo.",
      "The default mode is offline and deterministic, so accuracy and $0.00 cost can be checked by anyone.",
    ],
  },
];

const TOOLS_USED = [
  "GitHub Issues",
  "GitHub Pull Requests",
  "GitHub Actions",
  "GitHub Pages",
  "GitHub CLI",
  "Render blueprint",
  "Docker",
  "Docker Compose",
  "Kubernetes manifests",
  "pytest",
  "pytest-cov",
  "Vitest",
  "Testing Library",
  "ESLint",
  "TypeScript",
  "Next.js",
  "Playwright",
  "Chrome",
  "edge-tts",
  "FFmpeg",
  "Prometheus client",
  "ReportLab",
  "pypdf",
  "SQLAlchemy",
  "LangGraph",
  "LangChain",
  "MCP (Model Context Protocol)",
  "MCP Python SDK",
  "pgvector",
  "Redis",
  "boto3",
  "Unity Catalog",
];

const ARCH_STEPS = [
  { label: "Browser", detail: "Next.js static export on GitHub Pages.", small: "React + TypeScript" },
  { label: "FastAPI", detail: "Upload, ask, screen, reviews, amendments, agents, audit, metrics.", small: "Python + SQL" },
  { label: "Extraction + RAG", detail: "Page citations, rule parsing, chunk index, hybrid search.", small: "LangChain + pgvector" },
  { label: "Agent huddle", detail: "Six agents, QA disagreement, backend fix, compliance decision.", small: "LangGraph" },
  { label: "Data + audit", detail: "PostgreSQL/pgvector or SQLite, Redis queue, S3 option, JSON logs, Prometheus.", small: "Postgres · Redis · AWS" },
];

const DOCS = [
  { label: "README", note: "Overview, live links, run steps", file: "README.md" },
  { label: "Product brief (PRD)", note: "Stories, scope, acceptance criteria", file: "docs/PRD.md" },
  { label: "Architecture", note: "Data model, flows, deployment shape", file: "docs/ARCHITECTURE.md" },
  { label: "API contract", note: "Endpoints, payloads, errors", file: "docs/API.md" },
  { label: "Agent log", note: "Messages, disagreements, fixes, decisions", file: "docs/AGENT_LOG.md" },
  { label: "Evaluation report", note: "Accuracy, latency, cost, test pass rate", file: "docs/EVALUATION.md" },
  { label: "MCP tool server", note: "Tools, client config, demo command", file: "docs/MCP.md" },
];

const LIMITATIONS = [
  "Synthetic data only. No real patient data, no PHI, and no clinical use.",
  "The offline extractor uses deterministic rules over clear section headings. It handles several heading and marker styles plus OCR pages, but unusual sponsor layouts still need layout tuning and LLM extraction checks.",
  "Demo login uses two synthetic accounts and signed tokens, not SSO or MFA. Rate limits are in memory per API process, so a multi-replica deployment needs shared limits and an identity provider.",
  "If the live API is asleep or offline, the public site shows bundled synthetic data read-only and retries in the background until the API answers. Writes need the live API.",
  "LLM provider adapters are tested with mocked clients but off in the default demo, so reported cost is $0.00 and token counts are zero. Real provider calls need your own API keys.",
  "Uploads are processed inside the API request (20 MB cap). The Redis worker handles event logs, not bulk ingestion.",
  "The public API runs on a Render free web service with a Neon free Postgres database. Free instances sleep after idle time, so the first request can take about 50 seconds. AWS, Databricks, and Kubernetes manifests are reference assets because paid cloud accounts are not provisioned in this demo.",
  "Scores come from a small labeled set of 8 synthetic PDFs and 12 synthetic patients. Treat them as a smoke test, not clinical validation.",
  "Automated browser checks run in Chromium; Safari and Firefox were not run in CI.",
];

export default function AboutPage() {
  const [evaluation, setEvaluation] = useState<EvaluationReport | null>(null);
  const [metrics, setMetrics] = useState<MetricsPayload | null>(null);
  const [health, setHealth] = useState<HealthPayload | null>(null);
  const [loadNote, setLoadNote] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  // If the page first loaded snapshot data, load live data when the API wakes.
  useApiReconnect(() => {
    setReloadTick((tick) => tick + 1);
  });

  useEffect(() => {
    let cancelled = false;
    Promise.all([getEvaluation(), getMetrics(), getHealth()])
      .then(([evalData, metricsData, healthData]) => {
        if (cancelled) return;
        setEvaluation(evalData);
        setMetrics(metricsData);
        setHealth(healthData);
        setLoadNote(null);
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setLoadNote(error instanceof Error ? error.message : "Live metrics could not be loaded.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [reloadTick]);

  const evalAvailable = Boolean(evaluation && !evaluation.available);
  const tests = evaluation?.tests;

  return (
    <div>
      <header className="page-hero">
        <div>
          <p className="eyebrow">Field guide · About ProtocolPilot</p>
          <h1 className="display page-title">
            A calm cockpit for
            <br />
            <em>messy protocol work.</em>
          </h1>
          <p className="lede">
            Long protocols are hard to read, easy to misquote, and painful to amend. ProtocolPilot turns a
            synthetic protocol PDF into cited rules, a site checklist, screening results, amendment changes,
            and an audit trail. Then it shows how the six agents agreed, disagreed, and fixed the result.
          </p>
          <div className="hero-actions" style={{ marginTop: 20, marginBottom: 0 }}>
            <Link className="btn btn-primary" href="/">
              Open the flight deck <span className="arrow">→</span>
            </Link>
            <a className="btn btn-outline" href={assetUrl("demo/protocolpilot-demo.mp4")} download>
              Download demo video <span className="arrow">↓</span>
            </a>
          </div>
        </div>
        <div className="page-hero-side">
          <Stamp tone="lime">Synthetic data only</Stamp>
          <Stamp tone="ink">No PHI</Stamp>
          <Stamp tone="amber">Human in the loop</Stamp>
          <a className="section-head-link" href={REPO_URL} target="_blank" rel="noreferrer">
            github.com/fetachino/Protocol-Pilot ↗
          </a>
        </div>
      </header>

      {/* About + brand */}
      <section id="about" className="about-grid" aria-labelledby="about-title">
        <div className="panel-card prose">
          <p className="panel-kicker">About this build</p>
          <h2
            id="about-title"
            style={{
              margin: "0 0 12px",
              fontFamily: "var(--font-display)",
              fontSize: "clamp(1.6rem, 2.8vw, 2.2rem)",
              fontWeight: 600,
              letterSpacing: "-0.025em",
              lineHeight: 1.05,
            }}
          >
            Built like a product team, not a single prompt.
          </h2>
          <p>
            ProtocolPilot was built with a six-agent workflow. Product Manager wrote the brief, Architect
            wrote the contract, Backend and Frontend built against it, QA tested and blocked gaps, and
            Compliance checked citations and human review. The GitHub repo shows the real trail: issues as
            tickets, one branch per agent, pull requests, QA reviews, and CI checks before each merge.
          </p>
          <p>
            The demo runs fully offline by default. That means anyone can open it, upload the bundled
            synthetic PDFs, and get the same numbers without an API key. LLM provider adapters are
            included and tested with mock clients, while the live demo makes no paid calls and stores no
            keys in the repo.
          </p>
          <div className="chip-row" style={{ marginTop: 12 }}>
            {AGENT_ORDER.map((key) => (
              <span key={key} className="mini-chip">
                <span
                  className={`agent-orb agent-${agentMeta(key).color}`}
                  style={{ width: 18, height: 18, fontSize: "0.5rem" }}
                  aria-hidden="true"
                >
                  {agentMeta(key).short_name}
                </span>
                {agentMeta(key).short_name}
              </span>
            ))}
          </div>
        </div>

        <div className="stack">
          <div className="panel-card panel-card-dark">
            <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 12 }}>
              <LogoMark size={52} />
              <div>
                <p className="panel-kicker" style={{ marginBottom: 2 }}>
                  Brand mark
                </p>
                <p style={{ margin: 0, color: "var(--paper)", fontFamily: "var(--font-display)", fontSize: "1.3rem" }}>
                  A paper plane in a flight orbit.
                </p>
              </div>
            </div>
            <p>
              The logo is a folded paper plane on deep forest ink with a dashed lime orbit, clay and amber
              folds, and a small trail. It reads as “pilot”: a clear route from a long protocol to site work.
              The favicon is the same mark simplified for small sizes.
            </p>
          </div>
          <div className="panel-card">
            <p className="panel-kicker">Type and color</p>
            <h3>Editorial, not templated.</h3>
            <p className="muted" style={{ fontSize: "0.87rem" }}>
              Headlines use Fraunces with a soft, wonky setting. Body text uses Bricolage Grotesque. Labels
              and numbers use IBM Plex Mono. The palette is warm paper, forest ink, moss, clay, amber, and
              signal lime, with teal for support. No stock dashboard blue or purple gradients.
            </p>
            <div className="palette-row">
              {PALETTE.map((color) => (
                <span key={color.hex} className="swatch">
                  <i style={{ background: color.hex }} aria-hidden="true" />
                  {color.name}
                </span>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Demo video */}
      <section id="demo" className="about-video" aria-labelledby="about-demo-title">
        <SectionLabel index="01">Demo reel</SectionLabel>
        <div className="section-head">
          <h2 id="about-demo-title">Under two minutes, every click shown.</h2>
          <p>
            A narrated walk through the live app in simple English. A ring pulses around the cursor on each
            click so you can follow along.
          </p>
        </div>
        <div className="about-video-grid">
          <DemoVideo />
          <div className="panel-card">
            <p className="panel-kicker">In the video</p>
            <h3>The whole loop, start to finish.</h3>
            <ol style={{ margin: "0 0 14px", paddingLeft: 20, color: "var(--ink-2)", fontSize: "0.89rem", lineHeight: 1.65 }}>
              <li>The problem: long protocols and risky amendments.</li>
              <li>Upload a synthetic protocol PDF.</li>
              <li>Watch the six agents talk and fix a QA gate.</li>
              <li>Open the site checklist and tick a task.</li>
              <li>Screen synthetic patients and review a flagged item.</li>
              <li>Upload an amendment and see the rule diff.</li>
              <li>Check the audit trail and the metrics.</li>
            </ol>
            <div className="row-wrap">
              <a className="btn btn-outline btn-sm" href={assetUrl("demo/protocolpilot-demo.mp4")} download>
                Download MP4 <span className="arrow">↓</span>
              </a>
              <Link className="btn btn-ghost btn-sm" href="/protocols/1">
                Follow along live →
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Evaluation */}
      <section id="evaluation" style={{ marginBottom: 44 }} aria-labelledby="eval-title">
        <SectionLabel index="02">Evaluation</SectionLabel>
        <div className="section-head">
          <h2 id="eval-title">Evidence from labeled synthetic data.</h2>
          <p>
            The same harness runs in CI. It compares extracted rules against hand labels for 8 synthetic
            PDFs, checks every citation against the page text, and scores amendment diffs.
          </p>
        </div>
        <div className="panel-grid">
          <div className="span-7 panel-card">
            {evalAvailable && evaluation ? (
              <table className="eval-table">
                <thead>
                  <tr>
                    <th scope="col">Metric</th>
                    <th scope="col">Result</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>
                      Eligibility extraction accuracy
                      <br />
                      <small className="muted">
                        F1 {formatPercent(evaluation.eligibility?.f1, 1)} · {evaluation.eligibility?.true_positive ?? 0} true positives,{" "}
                        {evaluation.eligibility?.false_positive ?? 0} false positives,{" "}
                        {evaluation.eligibility?.false_negative ?? 0} false negatives
                      </small>
                    </td>
                    <td>{formatPercent(evaluation.eligibility?.accuracy, 1)}</td>
                  </tr>
                  <tr>
                    <td>
                      Citation accuracy
                      <br />
                      <small className="muted">
                        {evaluation.citation?.correct ?? 0} of {evaluation.citation?.rules_checked ?? 0} rule citations match the page quote
                      </small>
                    </td>
                    <td>{formatPercent(evaluation.citation?.accuracy, 1)}</td>
                  </tr>
                  <tr>
                    <td>
                      Visit schedule accuracy
                      <br />
                      <small className="muted">
                        F1 {formatPercent(evaluation.visits?.f1, 1)} · {evaluation.visits?.true_positive ?? 0} visit rows matched
                      </small>
                    </td>
                    <td>{formatPercent(evaluation.visits?.accuracy, 1)}</td>
                  </tr>
                  <tr>
                    <td>
                      Amendment change detection
                      <br />
                      <small className="muted">
                        F1 {formatPercent(evaluation.amendments?.f1, 1)} · exact change set {formatPercent(evaluation.amendments?.exact_match_accuracy, 1)} across{" "}
                        {evaluation.amendments?.amendments_checked ?? 0} amendments
                      </small>
                    </td>
                    <td>{formatPercent(evaluation.amendments?.accuracy, 1)}</td>
                  </tr>
                  <tr>
                    <td>
                      Test pass rate
                      <br />
                      <small className="muted">
                        {tests?.passed ?? 0} of {tests?.total ?? 0} executed tests
                        {tests?.backend
                          ? ` · backend ${tests.backend.passed ?? 0}/${tests.backend.total ?? 0}`
                          : ""}
                        {tests?.frontend
                          ? ` · frontend ${tests.frontend.passed ?? 0}/${tests.frontend.total ?? 0}`
                          : ""}
                        {tests?.skipped ? ` · ${tests.skipped} skipped locally` : ""}
                        {tests?.failed ? ` · ${tests.failed} failed` : ""}
                      </small>
                    </td>
                    <td>{formatPercent(tests?.pass_rate, 1)}</td>
                  </tr>
                  <tr>
                    <td>
                      Backend test coverage
                      <br />
                      <small className="muted">{tests?.coverage_scope ?? "pytest-cov"}</small>
                    </td>
                    <td>{formatPercent(tests?.coverage ?? tests?.coverage_percent, 1)}</td>
                  </tr>
                  <tr>
                    <td>Median pipeline latency (per document)</td>
                    <td>{formatMs(evaluation.latency_ms?.median)}</td>
                  </tr>
                  <tr>
                    <td>P95 pipeline latency</td>
                    <td>{formatMs(evaluation.latency_ms?.p95)}</td>
                  </tr>
                  <tr>
                    <td>Cost per document</td>
                    <td>{formatUsd(evaluation.cost?.per_document_usd)}</td>
                  </tr>
                </tbody>
              </table>
            ) : (
              <>
                <Notice tone="amber" title="Evaluation report not loaded">
                  {loadNote ?? "Run python scripts/run_eval.py in backend to generate docs/EVALUATION.md."}
                </Notice>
                {evaluation && (
                  <p className="muted" style={{ fontSize: "0.84rem", marginTop: 10 }}>
                    The API returned the placeholder response. The report is generated by the QA branch and
                    copied into docs/EVALUATION.md.
                  </p>
                )}
              </>
            )}
          </div>

          <div className="span-5 stack">
            <div className="panel-card">
              <p className="panel-kicker">Dataset</p>
              <h3>Small, labeled, and reproducible.</h3>
              <p className="muted" style={{ fontSize: "0.86rem" }}>
                4 base synthetic protocols, 4 amendments, 12 synthetic patients, and hand-written labels
                for every rule, visit, and expected change. Built with ReportLab so the test data is fully
                synthetic.
              </p>
              <div className="chip-row" style={{ marginTop: 10 }}>
                <span className="mini-chip">
                  <strong>{evaluation?.dataset?.documents ?? 8}</strong> PDFs
                </span>
                <span className="mini-chip">
                  <strong>{evaluation?.dataset?.base_protocols ?? 4}</strong> base protocols
                </span>
                <span className="mini-chip">
                  <strong>{evaluation?.dataset?.amendments ?? 4}</strong> amendments
                </span>
                <span className="mini-chip">
                  <strong>{evaluation?.dataset?.patients ?? 12}</strong> patients
                </span>
              </div>
            </div>
            <div className="panel-card">
              <p className="panel-kicker">Live demo metrics</p>
              <h3>{metrics ? `${metrics.documents_processed} documents processed` : "Loading metrics…"}</h3>
              {metrics ? (
                <p className="muted" style={{ fontSize: "0.86rem" }}>
                  Citation coverage {formatPercent(metrics.citation_coverage)} · median pipeline latency{" "}
                  {formatMs(metrics.median_pipeline_latency_ms)} · cost per document{" "}
                  {formatUsd(metrics.cost_per_document_usd)} · total tokens {metrics.total_tokens}.
                </p>
              ) : null}
              <a className="section-head-link" href={`${API_BASE}/metrics`} target="_blank" rel="noreferrer">
                Prometheus /metrics ↗
              </a>
            </div>
          </div>
        </div>
      </section>

      {/* Architecture */}
      <section id="architecture" style={{ marginBottom: 44 }} aria-labelledby="arch-title">
        <SectionLabel index="03">Architecture</SectionLabel>
        <div className="section-head">
          <h2 id="arch-title">One path from PDF to audited decision.</h2>
          <p>
            The live demo path is simple on purpose. Cloud services sit on the same seams so they can be
            switched on without a rewrite.
          </p>
        </div>
        <div className="ticket flow-panel">
          <div className="flow-steps">
            {ARCH_STEPS.map((step, index) => (
              <div key={step.label} style={{ display: "contents" }}>
                <div className="flow-step">
                  <small>{step.small}</small>
                  <strong>{step.label}</strong>
                  <span>{step.detail}</span>
                </div>
                {index < ARCH_STEPS.length - 1 ? (
                  <span className="flow-arrow" aria-hidden="true">
                    →
                  </span>
                ) : null}
              </div>
            ))}
          </div>
          <div className="chip-row" style={{ marginTop: 16 }}>
            <span className="mini-chip">
              <strong>Local:</strong> SQLite + local disk
            </span>
            <span className="mini-chip">
              <strong>Production:</strong> PostgreSQL 18 (Neon) + pgvector + Render Key Value
            </span>
            <span className="mini-chip">
              <strong>Files:</strong> S3 adapter or local disk
            </span>
            <span className="mini-chip">
              <strong>Telemetry:</strong> JSON logs + Prometheus + CloudWatch notes
            </span>
            <span className="mini-chip">
              <strong>Analytics:</strong> CSV export → Databricks Delta tables in Unity Catalog
            </span>
          </div>
          <p className="flow-note">
            Embeddings are 384-dimension vectors. On PostgreSQL the chunks table uses the pgvector vector
            type. On SQLite the same vectors are stored as JSON and scored in Python, so tests run anywhere.
          </p>
        </div>
      </section>

      {/* Tech stack */}
      <section id="stack" style={{ marginBottom: 44 }} aria-labelledby="stack-title">
        <SectionLabel index="04">Tech stack</SectionLabel>
        <div className="section-head">
          <h2 id="stack-title">The exact stack, in use.</h2>
          <p>
            Every item below is wired into the repo. Where a service needs cloud credentials, the demo
            keeps a local path so the app still runs end to end.
          </p>
        </div>
        <div className="stack-grid">
          {BRAND_STACK.map((group) => (
            <article key={group.title} className="stack-card">
              <h3>
                <span>{group.number}</span>
                {group.title}
              </h3>
              <ul>
                {group.items.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      </section>

      {/* Tools used */}
      <section id="tools" style={{ marginBottom: 44 }} aria-labelledby="tools-title">
        <SectionLabel index="05">Tools used</SectionLabel>
        <div className="section-head">
          <h2 id="tools-title">Tools used to build and ship this.</h2>
          <p>From ticket board to demo reel. All of these appear in the repo workflow or docs.</p>
        </div>
        <div className="panel-card">
          <div className="tool-cloud">
            {TOOLS_USED.map((tool) => (
              <span key={tool} className="tool-pill">
                {tool}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* Docs + limitations */}
      <section style={{ marginBottom: 20 }} aria-labelledby="docs-title">
        <SectionLabel index="06">Docs and limits</SectionLabel>
        <div className="panel-grid">
          <div className="span-6 panel-card">
            <h2 id="docs-title" style={{ fontFamily: "var(--font-display)", fontSize: "1.4rem", fontWeight: 600, letterSpacing: "-0.02em" }}>
              Read the paper trail.
            </h2>
            <div className="about-links" style={{ marginTop: 12 }}>
              {DOCS.map((doc) => (
                <a
                  key={doc.file}
                  className="doc-link"
                  href={`${REPO_URL}/blob/main/${doc.file}`}
                  target="_blank"
                  rel="noreferrer"
                >
                  <span style={{ color: "var(--ink)", fontFamily: "var(--font-body)", fontSize: "0.88rem", fontWeight: 600 }}>
                    {doc.label}
                  </span>
                  <span>
                    {doc.note} ↗
                  </span>
                </a>
              ))}
            </div>
          </div>
          <div className="span-6 panel-card">
            <h2 style={{ fontFamily: "var(--font-display)", fontSize: "1.4rem", fontWeight: 600, letterSpacing: "-0.02em" }}>
              Limits and honest notes.
            </h2>
            <ul className="limitation-list" style={{ marginTop: 12, gridTemplateColumns: "1fr" }}>
              {LIMITATIONS.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      <section className="panel-card panel-card-dark" aria-label="System modes">
        <p className="panel-kicker">Current system modes</p>
        <div className="chip-row">
          <span className="mini-chip mini-chip-lime">
            <strong>API:</strong> {health?.status ?? "checking"}
          </span>
          <span className="mini-chip mini-chip-lime">
            <strong>Database:</strong> {health?.database ?? "checking"}
          </span>
          <span className="mini-chip mini-chip-lime">
            <strong>Queue:</strong> {health?.queue ?? "checking"}
          </span>
          <span className="mini-chip mini-chip-lime">
            <strong>LLM:</strong> {health?.llm_provider ?? "checking"}
          </span>
          <span className="mini-chip mini-chip-lime">
            <strong>Vector:</strong> {health?.vector_store ?? "checking"}
          </span>
          <span className="mini-chip mini-chip-lime">
            <strong>Auth:</strong> {health?.auth ?? "checking"}
          </span>
          <span className="mini-chip mini-chip-lime">
            <strong>OCR:</strong> {health?.ocr ?? "checking"}
          </span>
        </div>
        <p style={{ margin: "12px 0 0", color: "rgba(244,238,225,0.66)", fontSize: "0.82rem" }}>
          The live app checks the API on load. If the API is asleep or down, it shows bundled synthetic
          data read-only and keeps retrying until the live API answers.
        </p>
      </section>
    </div>
  );
}
