"use client";

import { SemanticBoundary } from "@/components/primitives/surfaces";
import { MetaLabel } from "@/components/primitives/typography";
import type { IncidentPresentationProjection } from "@/lib/investigation/projection-types";
import { cn } from "@/lib/utils";
import { ApprovalPanel, type ApprovalMutationHandlers } from "../approval-panel";

/**
 * Phase 2 human boundary: the approval checkpoint rendered as an explicit
 * SEMANTIC BOUNDARY (Phase 1 primitive), never a celebratory call to
 * action. It names the distinct stages — proposed remediation, approval
 * requested, decision, execution, recovery verification — so crossing the
 * gate is never read as "recovered". The underlying `ApprovalPanel` (with
 * its server-confirmed, non-optimistic mutation contract and its exact
 * unavailable reasons) is rendered unchanged.
 */
function stageLabel(projection: IncidentPresentationProjection): string {
  const approval = projection.approval;
  if (approval.available) {
    if (approval.value.resolved) {
      return `Decision recorded: ${approval.value.decision ?? "unknown"}`;
    }
    if (approval.value.required) return "Approval requested — awaiting a human decision";
    return "No human-approval gate was required";
  }
  if (projection.actionProposal.available) return "Remediation proposed — not yet at a human gate";
  return "Human-approval gate not reached";
}

export function ApprovalGate({
  projection,
  approvalMutation,
  className,
}: {
  projection: IncidentPresentationProjection;
  approvalMutation?: ApprovalMutationHandlers;
  className?: string;
}) {
  return (
    <SemanticBoundary className={cn("min-w-0 overflow-hidden py-4", className)}>
      <div className="flex flex-col gap-1">
        <MetaLabel as="h3">Human authority boundary</MetaLabel>
        <p className="font-mono text-xs text-text-secondary">{stageLabel(projection)}</p>
      </div>
      <div className="mt-3 min-w-0 [&_pre]:max-w-full [&_pre]:overflow-x-auto">
        <ApprovalPanel
          approval={projection.approval}
          approvalMutationSupported={projection.capabilities.approvalMutationSupported}
          mutation={approvalMutation}
        />
      </div>
    </SemanticBoundary>
  );
}
