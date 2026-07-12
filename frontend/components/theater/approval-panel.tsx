"use client";

import { useRef, useState } from "react";
import { CardTitle, Body, Caption } from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { UnavailableState } from "@/components/status/unavailable-state";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import type { ApprovalPresentation, Maybe } from "@/lib/investigation/projection-types";

export interface ApprovalMutationHandlers {
  onApprove: (decision: "approved" | "rejected", reason: string) => void;
  isPending: boolean;
  errorMessage: string | null;
}

export function ApprovalPanel({
  approval,
  approvalMutationSupported,
  mutation,
  className,
}: {
  approval: Maybe<ApprovalPresentation>;
  approvalMutationSupported: boolean;
  mutation?: ApprovalMutationHandlers;
  className?: string;
}) {
  const [reason, setReason] = useState("");
  // Blocks a second submission fired before React re-renders with
  // `mutation.isPending === true` (e.g. a genuine double click lands both
  // events in the same task, ahead of the state update). Cleared once a
  // submission actually fails, so a real retry after an error is never
  // blocked; the backend's own idempotency guard is the final authority
  // either way, this is purely a client-side "don't send it twice" courtesy.
  // Only ever read/written inside the click handler below, never during
  // render, so it never fights the `react-hooks/refs` rule.
  const hasSubmittedRef = useRef(false);

  const submit = (decision: "approved" | "rejected", currentReason: string, mutation: ApprovalMutationHandlers) => {
    if (mutation.isPending || (hasSubmittedRef.current && !mutation.errorMessage)) return;
    hasSubmittedRef.current = true;
    mutation.onApprove(decision, currentReason);
  };

  if (!approval.available) {
    return (
      <div className={className}>
        <CardTitle className="mb-3">Human approval</CardTitle>
        <UnavailableState reason={approval.reason} />
      </div>
    );
  }

  const { value } = approval;
  const pendingDecision = value.required && !value.resolved;

  return (
    <div className={className}>
      <CardTitle className="mb-3">Human approval</CardTitle>
      <div className="flex flex-col gap-3">
        {value.hypothesisExcerpt ? <Body>{value.hypothesisExcerpt}</Body> : null}

        {value.proposedAction ? (
          <div className="rounded-md border border-border-subtle bg-surface p-3">
            <Caption className="mb-1 font-mono uppercase tracking-wide">Proposed action</Caption>
            <pre className="overflow-x-auto text-xs text-text-secondary">{JSON.stringify(value.proposedAction, null, 2)}</pre>
          </div>
        ) : null}

        {!value.required ? (
          <UnavailableState variant="inline" reason="This investigation never reached a human-approval gate." />
        ) : value.resolved ? (
          <div className="flex items-center gap-2">
            <StatusBadge status={value.decision === "approved" ? "supported" : "contradicted"} label={`Decision: ${value.decision ?? "unknown"}`} />
            {!value.reason ? <UnavailableState variant="inline" reason="Reason text is not exposed by the current API contract." /> : null}
          </div>
        ) : pendingDecision && approvalMutationSupported && mutation ? (
          <div className="flex flex-col gap-2">
            <StatusBadge status="pending_human" />
            <Textarea
              placeholder="Optional reason"
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              disabled={mutation.isPending}
            />
            <div className="flex gap-2">
              <Button size="sm" disabled={mutation.isPending} onClick={() => submit("approved", reason, mutation)}>
                Approve
              </Button>
              <Button size="sm" variant="destructive" disabled={mutation.isPending} onClick={() => submit("rejected", reason, mutation)}>
                Reject
              </Button>
            </div>
            {mutation.errorMessage ? <UnavailableState variant="inline" reason={mutation.errorMessage} /> : null}
          </div>
        ) : (
          <div className="flex flex-col gap-1">
            <StatusBadge status="pending_human" />
            <UnavailableState
              variant="inline"
              reason="Approval mutation is not available in this view (read-only historical replay)."
            />
          </div>
        )}
      </div>
    </div>
  );
}
