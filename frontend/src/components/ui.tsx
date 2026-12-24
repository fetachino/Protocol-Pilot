import type { ReactNode } from "react";

import { agentMeta } from "@/lib/agents";
import { formatPercent, titleCase } from "@/lib/format";
import type { Citation, ScreeningStatus } from "@/lib/types";

export type Tone = "moss" | "clay" | "amber" | "ink" | "muted" | "lime" | "teal";

interface StampProps {
  children: ReactNode;
  tone?: Tone;
  className?: string;
}

/** A small rubber-stamp label. */
export function Stamp({ children, tone = "ink", className = "" }: StampProps) {
  return <span className={`stamp stamp-${tone} ${className}`.trim()}>{children}</span>;
}

const STATUS_TONES: Record<string, Tone> = {
  eligible: "moss",
  pass: "moss",
  done: "moss",
  resolved: "moss",
  approved: "moss",
  ineligible: "clay",
  fail: "clay",
  rejected: "clay",
  blocked: "clay",
  needs_review: "amber",
  uncertain: "amber",
  open: "amber",
  pending: "amber",
  not_screened: "muted",
  removed: "clay",
  added: "teal",
  changed: "amber",
};

export function statusTone(status: string): Tone {
  return STATUS_TONES[status] ?? "muted";
}

export function StatusStamp({ status, label }: { status: string; label?: string }) {
  return <Stamp tone={statusTone(status)}>{label ?? titleCase(status)}</Stamp>;
}

export function PatientStatusStamp({ status }: { status: ScreeningStatus | string }) {
  const labels: Record<string, string> = {
    eligible: "Eligible",
    ineligible: "Ineligible",
    needs_review: "Needs human review",
    not_screened: "Not screened",
  };
  return <Stamp tone={STATUS_TONES[status] ?? "muted"}>{labels[status] ?? titleCase(status)}</Stamp>;
}

export function AgentBadge({
  agentKey,
  size = "md",
  showName = true,
}: {
  agentKey: string;
  size?: "sm" | "md" | "lg";
  showName?: boolean;
}) {
  const meta = agentMeta(agentKey);
  return (
    <span className={`agent-badge agent-badge-${size}`}>
      <span className={`agent-orb agent-${meta.color}`} aria-hidden="true">
        {meta.short_name}
      </span>
      {showName ? <span className="agent-badge-name">{meta.name}</span> : null}
    </span>
  );
}

export function Meter({ value, tone = "moss" }: { value: number; tone?: Tone }) {
  const clamped = Math.max(0, Math.min(1, value));
  return (
    <span className="meter" role="img" aria-label={`${formatPercent(clamped)} complete`}>
      <span className={`meter-fill meter-fill-${tone}`} style={{ width: `${clamped * 100}%` }} />
    </span>
  );
}

export function Confidence({ value, showNumber = true }: { value: number; showNumber?: boolean }) {
  const tone: Tone = value >= 0.85 ? "moss" : value >= 0.75 ? "amber" : "clay";
  return (
    <span className="confidence">
      <Meter value={value} tone={tone} />
      {showNumber ? <span className="confidence-number">{formatPercent(value)}</span> : null}
    </span>
  );
}

/** Page citation with the exact quote from the protocol PDF. */
export function CitationCard({ citation, compact = false }: { citation: Citation; compact?: boolean }) {
  return (
    <figure className={`citation ${compact ? "citation-compact" : ""}`.trim()}>
      <figcaption className="citation-page">
        <span className="citation-pin" aria-hidden="true" />
        Page {citation.page}
        {citation.section ? <span className="citation-section">{citation.section}</span> : null}
      </figcaption>
      <blockquote className="citation-quote">“{citation.quote}”</blockquote>
    </figure>
  );
}

export function Notice({
  tone = "ink",
  title,
  children,
}: {
  tone?: "ink" | "clay" | "amber" | "moss";
  title?: string;
  children: ReactNode;
}) {
  return (
    <div className={`notice notice-${tone}`} role="status">
      {title ? <strong className="notice-title">{title}</strong> : null}
      <div className="notice-body">{children}</div>
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty-state">
      <span className="empty-state-plane" aria-hidden="true">
        ↗
      </span>
      <h3>{title}</h3>
      {children ? <p>{children}</p> : null}
    </div>
  );
}

export function SectionLabel({ index, children }: { index?: string; children: ReactNode }) {
  return (
    <p className="section-label">
      {index ? <span className="section-index">{index}</span> : null}
      <span>{children}</span>
    </p>
  );
}

export function KeyValue({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="kv">
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}
