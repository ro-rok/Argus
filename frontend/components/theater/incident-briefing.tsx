"use client";

import type { ReactNode } from "react";
import { StatusBadge } from "@/components/status/status-badge";
import type { EvidenceGraphProjection } from "@/lib/investigation/evidence-graph-types";
import type { IncidentPresentationProjection, Maybe } from "@/lib/investigation/projection-types";
import { describeAggregateStructuralStatus, describeSemantic, isGroundingUnavailable } from "@/lib/investigation/grounding-presentation";
import { formatConfidence } from "@/lib/workspace/investigation-index";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import { cn } from "@/lib/utils";

/**
 * The briefing strip under the Incident Spine: the five things an operator
 * asks first (what broke, how, how sure, who decided, what was gathered),
 * each read straight from the projection or evidence graph. Model claims
 * are labelled as claims; an absent value says so instead of showing a
 * placeholder.
 *
 * Deliberately rendered OUTSIDE the spine's <header>: the header owns the
 * single authoritative lifecycle label, and nothing here may compete with it.
 */
export function IncidentBriefing({
  projection,
  evidenceGraph,
}: {
  projection: IncidentPresentationProjection;
  evidenceGraph: Maybe<EvidenceGraphProjection>;
}) {
  const setView = useInvestigationTheaterStore((state) => state.setView);
  const selectClaim = useInvestigationTheaterStore((state) => state.selectClaim);

  const graph = evidenceGraph.available && evidenceGraph.value.metadata.claimLevelDataAvailable ? evidenceGraph.value : null;
  const claim = (field: string) => graph?.claims.find((candidate) => candidate.assertionField === field) ?? null;
  const rootCause = claim("root_cause_component");
  const mechanism = claim("failure_mechanism");
  const mechanismSemantic = mechanism ? graph?.groundingResults.find((result) => result.claimField === "failure_mechanism") : undefined;
  const semantic = mechanismSemantic ? describeSemantic(mechanismSemantic.semantic) : null;
  const aggregate = projection.hypothesis.available ? describeAggregateStructuralStatus(projection.hypothesis.value.structuredCausalStatus) : null;

  const tool = projection.evidence.filter((item) => item.kind === "tool_observation").length;
  const context = projection.evidence.length - tool;

  const approval = projection.approval.available ? projection.approval.value : null;
  const decisionValue = approval
    ? approval.decision
      ? capitalize(approval.decision)
      : approval.required && !approval.resolved
        ? "Awaiting decision"
        : approval.required
          ? "Resolved"
          : "Not required"
    : null;

  const openClaim = (field: string) => {
    selectClaim(field);
    setView("evidence_graph");
  };

  return (
    <section aria-label="Investigation briefing" className="grid grid-cols-2 overflow-hidden rounded-lg border border-rule-standard bg-surface-field lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1.6fr)_minmax(0,0.8fr)_minmax(0,1fr)_minmax(0,1fr)]">
      {rootCause || mechanism ? (
        <>
          <BriefingCell label="Root cause" qualifier="Model claim" className="col-span-2 lg:col-span-1" graphAction={rootCause ? { label: "Inspect root cause claim in the evidence graph", onActivate: () => openClaim("root_cause_component") } : undefined}>
            {rootCause ? <span className="font-mono text-sm">{rootCause.value}</span> : <Muted>Not claimed</Muted>}
          </BriefingCell>
          <BriefingCell label="Failure mechanism" qualifier="Model claim" className="col-span-2 lg:col-span-1" graphAction={mechanism ? { label: "Inspect mechanism claim in the evidence graph", onActivate: () => openClaim("failure_mechanism") } : undefined}>
            {mechanism ? (
              <span className="flex flex-col gap-1.5">
                <span className="line-clamp-2 text-sm">{mechanism.value}</span>
                {semantic && !isGroundingUnavailable(semantic) ? <StatusBadge status={semantic.role} label={`Semantic · ${semantic.headline}`} className="w-fit" /> : null}
              </span>
            ) : (
              <Muted>Not claimed</Muted>
            )}
          </BriefingCell>
        </>
      ) : (
        <BriefingCell label="Hypothesis" qualifier="Model claim" className="col-span-2 lg:col-span-2">
          {projection.hypothesis.available ? (
            <span className="flex flex-col gap-1.5">
              <span className="line-clamp-2 text-sm">{projection.hypothesis.value.excerpt}</span>
              {aggregate ? <StatusBadge status={aggregate.role} label={aggregate.headline} className="w-fit" /> : null}
            </span>
          ) : (
            <Muted title={projection.hypothesis.reason}>No hypothesis yet</Muted>
          )}
        </BriefingCell>
      )}
      <BriefingCell label="Confidence">
        {projection.confidence.available ? (
          <span className="font-mono text-lg tabular-nums">{formatConfidence(projection.confidence.value.value) ?? String(projection.confidence.value.value)}</span>
        ) : (
          <Muted title={projection.confidence.reason}>Not recorded</Muted>
        )}
      </BriefingCell>
      <BriefingCell label="Human decision" accent={Boolean(approval?.required)}>
        {decisionValue ? <span className="text-sm">{decisionValue}</span> : <Muted title={projection.approval.available ? undefined : projection.approval.reason}>Not recorded</Muted>}
      </BriefingCell>
      <BriefingCell label="Evidence" className="col-span-2 lg:col-span-1" onActivate={projection.evidence.length > 0 ? () => setView("evidence") : undefined}>
        <span className="flex flex-col gap-0.5">
          <span className="font-mono text-lg tabular-nums">{projection.evidence.length}</span>
          <span className="text-[0.6875rem] text-text-muted">
            {tool} tool · {context} context
          </span>
        </span>
      </BriefingCell>
    </section>
  );
}

function BriefingCell({
  label,
  qualifier,
  children,
  className,
  onActivate,
  graphAction,
  accent = false,
}: {
  label: string;
  qualifier?: string;
  children: ReactNode;
  className?: string;
  onActivate?: () => void;
  /** A separate, explicitly named control, so the cell's own text (e.g. a
   * claim value) never doubles as a button name. */
  graphAction?: { label: string; onActivate: () => void };
  accent?: boolean;
}) {
  const content = (
    <>
      <span className="flex items-center gap-2">
        <span className="font-mono text-[0.625rem] uppercase tracking-[0.12em] text-text-muted">{label}</span>
        {qualifier ? <span className="rounded-sm border border-rule-standard px-1 font-mono text-[0.5625rem] uppercase tracking-[0.08em] text-text-muted">{qualifier}</span> : null}
        {graphAction ? (
          <button
            type="button"
            onClick={graphAction.onActivate}
            aria-label={graphAction.label}
            title="View in evidence graph"
            className="ml-auto rounded-sm font-mono text-[0.625rem] uppercase tracking-[0.1em] text-text-muted transition-colors hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
          >
            Graph ↗
          </button>
        ) : null}
      </span>
      <span className="min-w-0 break-words text-text-primary">{children}</span>
    </>
  );
  const base = cn(
    "flex min-w-0 flex-col gap-2 border-b border-r border-rule-quiet px-4 py-3 text-left lg:border-b-0 [&:last-child]:border-r-0",
    accent && "shadow-[inset_2px_0_0_var(--semantic-human)]",
    className,
  );
  if (!onActivate) return <div className={base}>{content}</div>;
  return (
    <button type="button" onClick={onActivate} className={cn(base, "transition-colors duration-150 hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring")}>
      {content}
    </button>
  );
}

function Muted({ children, title }: { children: ReactNode; title?: string }) {
  return (
    <span className="text-sm text-text-muted" title={title}>
      {children}
    </span>
  );
}

function capitalize(value: string): string {
  return value.charAt(0).toUpperCase() + value.slice(1).replace(/_/g, " ");
}
