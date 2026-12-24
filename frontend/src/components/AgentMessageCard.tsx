import { agentMeta } from "@/lib/agents";
import { formatDate, formatPercent } from "@/lib/format";
import type { AgentMessage } from "@/lib/types";

import { AgentBadge, CitationCard, Confidence, Stamp } from "./ui";

/** One structured message between agents. Used in the workspace and on /agents. */
export default function AgentMessageCard({ message }: { message: AgentMessage }) {
  const from = agentMeta(message.from_agent);
  const to = agentMeta(message.to_agent);
  const structured = message.structured && Object.keys(message.structured).length > 0;

  return (
    <article className={`agent-message agent-message-${message.kind}`}>
      <AgentBadge agentKey={message.from_agent} size="md" showName={false} />
      <div>
        <div className="message-top">
          <span className="message-route">
            <span>{from.short_name}</span>
            <span className="arrow" aria-hidden="true">
              →
            </span>
            <span>{to.short_name}</span>
          </span>
          <span className={`kind-chip kind-${message.kind}`}>{message.kind}</span>
          <span className="message-seq">
            #{message.seq} · {formatDate(message.created_at)}
          </span>
        </div>
        <h4 className="message-subject">{message.subject}</h4>
        <p className="message-body">{message.body}</p>
        {message.citations.length > 0 ? (
          <div className="message-citations">
            {message.citations.slice(0, 2).map((citation, index) => (
              <CitationCard
                key={`${message.id}-cite-${index}`}
                citation={citation}
                compact
              />
            ))}
          </div>
        ) : null}
        <div className="message-foot">
          <Confidence value={message.confidence} />
          {structured ? (
            <details className="structured-details">
              <summary>Structured payload</summary>
              <pre className="json-block">{JSON.stringify(message.structured, null, 2)}</pre>
            </details>
          ) : null}
        </div>
      </div>
    </article>
  );
}

/** Small label used in run summary rows. */
export function RunStamp({ hasDisagreement }: { hasDisagreement: boolean }) {
  return (
    <Stamp tone={hasDisagreement ? "amber" : "moss"}>
      {hasDisagreement ? "QA raised a gate" : "Approved by all six"}
    </Stamp>
  );
}

export function messageConfidenceLabel(value: number): string {
  return formatPercent(value);
}
