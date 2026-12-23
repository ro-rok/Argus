import type { ReactNode } from "react";
import { StatusBadge } from "@/components/status/status-badge";
import { MetadataLabel } from "@/components/status/metadata-label";
import { MetricValue } from "@/components/status/metric-value";
import { UnavailableState } from "@/components/status/unavailable-state";
import { cn } from "@/lib/utils";

/**
 * Evidence is a first-class visual primitive of ARGUS (Phase J). This
 * component is NOT wired to real incident data in M10.1 -- it exists so
 * the future Investigation Theater/Evidence Graph (M10.2+) inherits one
 * consistent evidence presentation instead of inventing its own per
 * feature. Real usage examples only appear in the internal foundation
 * showcase (app/foundation), never in a public product route.
 */

type MetadataRow = { label: string; value: ReactNode };

type ToolObservationCardProps = {
  kind: "tool_observation";
  evidenceId: string;
  toolName: string;
  subject: string;
  status: string;
  value?: number | string | null;
  unit?: string;
  unavailableReason?: string;
  metadata?: MetadataRow[];
  className?: string;
};

type RetrievedContextCardProps = {
  kind: "retrieved_context";
  evidenceId: string;
  title: string;
  description?: ReactNode;
  status: string;
  unavailableReason?: string;
  metadata?: MetadataRow[];
  className?: string;
};

export type EvidenceCardProps = ToolObservationCardProps | RetrievedContextCardProps;

const KIND_LABEL: Record<EvidenceCardProps["kind"], string> = {
  tool_observation: "Tool observation",
  retrieved_context: "Retrieved context",
};

function EvidenceCardShell({
  kindLabel,
  evidenceId,
  status,
  metadata,
  className,
  children,
}: {
  kindLabel: string;
  evidenceId: string;
  status: string;
  metadata?: MetadataRow[];
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={cn(
        "flex flex-col gap-3 rounded-lg border border-border-subtle bg-surface p-4 transition-colors hover:border-border-strong",
        className,
      )}
    >
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
        <span className="text-meta inline-block first-letter:uppercase text-text-muted">{kindLabel}</span>
        <span className="min-w-0 font-mono text-meta [overflow-wrap:anywhere] text-text-muted">{evidenceId}</span>
      </div>

      {children}

      {metadata && metadata.length > 0 ? (
        <div className="flex flex-col gap-1 border-t border-border-subtle pt-3">
          {metadata.map((row) => (
            <MetadataLabel key={row.label} label={row.label} value={row.value} />
          ))}
        </div>
      ) : null}

      <div>
        <StatusBadge status={status} />
      </div>
    </div>
  );
}

export function EvidenceCard(props: EvidenceCardProps) {
  if (props.kind === "tool_observation") {
    const { evidenceId, toolName, subject, status, value, unit, unavailableReason, metadata, className } = props;
    return (
      <EvidenceCardShell
        kindLabel={KIND_LABEL.tool_observation}
        evidenceId={evidenceId}
        status={status}
        metadata={metadata}
        className={className}
      >
        <div className="flex flex-col gap-0.5">
          <span className="font-mono text-sm text-text-secondary">{toolName}</span>
          <span className="text-sm text-text-muted">{subject}</span>
        </div>
        <div className="text-2xl font-medium">
          {value === undefined ? null : (
            <MetricValue value={value ?? null} unit={unit} unavailableReason={unavailableReason} />
          )}
        </div>
        {value === undefined && unavailableReason ? (
          <UnavailableState variant="inline" reason={unavailableReason} />
        ) : null}
      </EvidenceCardShell>
    );
  }

  const { evidenceId, title, description, status, unavailableReason, metadata, className } = props;
  return (
    <EvidenceCardShell
      kindLabel={KIND_LABEL.retrieved_context}
      evidenceId={evidenceId}
      status={status}
      metadata={metadata}
      className={className}
    >
      <div className="flex flex-col gap-1">
        <span className="text-sm font-medium text-text-primary">{title}</span>
        {description ? <span className="text-sm text-text-muted">{description}</span> : null}
      </div>
      {unavailableReason ? <UnavailableState variant="inline" reason={unavailableReason} /> : null}
    </EvidenceCardShell>
  );
}
