"use client";

import Link from "next/link";
import { useMemo, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { ArrowUpRight, ShieldCheck } from "lucide-react";
import { EmptyState } from "@/components/primitives/states";
import { UnavailableState } from "@/components/status/unavailable-state";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { useIncidentsList } from "@/lib/hooks/use-incidents-list";
import { useApproveIncident } from "@/lib/hooks/use-approve-incident";
import { useHasMounted } from "@/lib/hooks/use-has-mounted";
import { useNow } from "@/lib/hooks/use-now";
import { isApiBaseUrlConfigured } from "@/lib/env/client";
import { InvestigationApiError } from "@/lib/api/investigations";
import type { IncidentRecordDTO } from "@/lib/investigation/incident-types";
import { formatConfidence, formatRelativeTime } from "@/lib/workspace/investigation-index";
import { buildApprovalQueues, objectRows } from "@/lib/workspace/workspace-views";
import { cn } from "@/lib/utils";
import { InvestigationResultsSkeleton } from "./investigation-results";
import { KeyValueList, Panel, ProvenanceLabel } from "./workspace-ui";

/**
 * The approvals queue: every live investigation stopped at the human
 * approval gate, oldest first, with the evidence a reviewer needs and the
 * real `POST /incidents/{id}/approve` decision. Nothing here is optimistic:
 * an item leaves the queue only after the backend confirms the decision.
 */
export function ApprovalsView() {
  const hasMounted = useHasMounted();
  const configured = isApiBaseUrlConfigured();
  const query = useIncidentsList({ enabled: configured });
  const queues = useMemo(() => buildApprovalQueues(query.data), [query.data]);
  const searchParams = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();

  const requestedId = searchParams.get("incident");
  const selected = queues.pending.find((incident) => incident.incident_id === requestedId) ?? queues.pending[0] ?? null;
  const select = (incidentId: string) => router.replace(`${pathname}?incident=${encodeURIComponent(incidentId)}`, { scroll: false });

  if (!configured) {
    return <UnavailableState reason="The ARGUS backend is not configured for this deployment, so there is no approval queue to show." />;
  }
  if (!hasMounted || query.isLoading) {
    return (
      <Panel title="Awaiting decision">
        <InvestigationResultsSkeleton rows={3} />
      </Panel>
    );
  }
  if (query.isError) {
    return (
      <UnavailableState
        reason={
          query.error instanceof InvestigationApiError && query.error.status !== 502 && query.error.status !== 0
            ? `The approval queue could not be loaded: ${query.error.message}`
            : "The ARGUS backend could not be reached, so the approval queue cannot be loaded. No decision can be recorded until it is back."
        }
      />
    );
  }

  return (
    <div className="grid min-w-0 grid-cols-1 gap-6 lg:grid-cols-[minmax(18rem,23rem)_minmax(0,1fr)] lg:items-start">
      <div className="flex min-w-0 flex-col gap-6">
        <Panel title="Awaiting decision" count={queues.pending.length} description="Oldest first. Each one is paused until a person decides.">
          {queues.pending.length === 0 ? (
            <EmptyState
              className="border-y-0 py-10"
              icon={<ShieldCheck className="size-6" />}
              title="No decisions waiting"
              description="No live investigation is paused at the approval gate."
            />
          ) : (
            <ul aria-label="Investigations awaiting a decision" className="divide-y divide-rule-quiet">
              {queues.pending.map((incident) => (
                <li key={incident.incident_id}>
                  <QueueItem incident={incident} selected={selected?.incident_id === incident.incident_id} onSelect={() => select(incident.incident_id)} />
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel title="Recently decided" count={queues.decided.length}>
          {queues.decided.length === 0 ? (
            <p className="px-4 py-6 text-sm text-text-muted">No approval decisions have been recorded yet.</p>
          ) : (
            <ul aria-label="Recent approval decisions" className="divide-y divide-rule-quiet">
              {queues.decided.slice(0, 8).map((incident) => (
                <li key={incident.incident_id}>
                  <DecidedItem incident={incident} />
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>

      <div className="min-w-0 lg:sticky lg:top-20">
        {selected ? (
          <ApprovalReview key={selected.incident_id} incident={selected} />
        ) : (
          <EmptyState title="Nothing to review" description="When an investigation reaches the approval gate, its proposed action and evidence appear here." />
        )}
      </div>
    </div>
  );
}

function QueueItem({ incident, selected, onSelect }: { incident: IncidentRecordDTO; selected: boolean; onSelect: () => void }) {
  const now = useNow();
  const waiting = now !== null ? formatRelativeTime(incident.updated_at, now) : null;
  const confidence = incident.hypothesis?.trim() ? formatConfidence(incident.confidence) : null;
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onSelect}
      className={cn(
        "relative flex w-full flex-col gap-1.5 px-4 py-3 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring",
        selected ? "bg-surface-selected" : "hover:bg-surface-hover",
      )}
    >
      <span aria-hidden className="argus-select-marker absolute inset-y-2 left-0 w-0.5 rounded-full bg-semantic-human" />
      <span className="flex items-center justify-between gap-2">
        <span className="truncate font-mono text-xs text-text-muted">{incident.incident_id}</span>
        {waiting ? <span className="shrink-0 font-mono text-[0.6875rem] tabular-nums text-semantic-human">waiting {waiting.replace(" ago", "")}</span> : null}
      </span>
      <span className="text-sm font-medium text-text-primary">{incident.service}</span>
      <span className="line-clamp-2 text-xs text-text-muted">{incident.alert_text}</span>
      {confidence ? <span className="font-mono text-[0.6875rem] text-text-secondary">{confidence} confidence</span> : null}
    </button>
  );
}

function DecidedItem({ incident }: { incident: IncidentRecordDTO }) {
  const now = useNow();
  const decision = incident.approval_decision;
  return (
    <Link
      href={`/incidents/${encodeURIComponent(incident.incident_id)}`}
      className="group flex items-center justify-between gap-3 px-4 py-2.5 transition-colors hover:bg-surface-hover focus-visible:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring"
    >
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className="truncate font-mono text-xs text-text-muted">{incident.incident_id}</span>
        <span className="truncate text-sm text-text-primary">{incident.service}</span>
      </span>
      <span className="flex shrink-0 flex-col items-end gap-1">
        <StatusBadge status={decision === "approved" ? "supported" : decision === "rejected" ? "contradicted" : "pending_human"} label={decision.charAt(0).toUpperCase() + decision.slice(1)} />
        {now !== null ? <span className="font-mono text-[0.625rem] text-text-muted">{formatRelativeTime(incident.updated_at, now)}</span> : null}
      </span>
    </Link>
  );
}

function decisionErrorCopy(error: unknown): string {
  if (!(error instanceof InvestigationApiError)) return "The decision could not be submitted.";
  if (error.status === 401 || error.status === 403) return "You do not have permission to record a decision on this investigation.";
  if (error.status === 409) return `This investigation is no longer awaiting a decision: ${error.message}`;
  if (error.status === 502 || error.status === 0) return "The ARGUS backend could not be reached. No decision was recorded.";
  return error.message;
}

function ApprovalReview({ incident }: { incident: IncidentRecordDTO }) {
  const queryClient = useQueryClient();
  const mutation = useApproveIncident(incident.incident_id);
  const [reason, setReason] = useState("");
  const [confirming, setConfirming] = useState<"approved" | "rejected" | null>(null);
  // A double click lands both events before React re-renders with
  // `isPending`, so the submit guard lives in a ref (same courtesy as
  // ApprovalPanel); the backend's own idempotency check is authoritative.
  const submittedRef = useRef(false);

  const interrupt = incident.interrupt ?? null;
  const proposedAction = (interrupt?.proposed_action ?? incident.proposed_action) as Record<string, unknown> | undefined;
  const recovery = (interrupt?.recovery_criteria ?? incident.recovery_criteria) as Record<string, unknown> | undefined;
  const actionRows = objectRows(proposedAction);
  const recoveryRows = objectRows(recovery);
  const hypothesis = (interrupt?.hypothesis as string | undefined) ?? incident.hypothesis;
  const confidence = formatConfidence(typeof interrupt?.confidence === "number" ? interrupt.confidence : incident.hypothesis?.trim() ? incident.confidence : null);

  function submit(decision: "approved" | "rejected") {
    if (mutation.isPending || (submittedRef.current && !mutation.isError)) return;
    submittedRef.current = true;
    mutation.mutate(
      { decision, reason: reason.trim() },
      {
        onSuccess: () => queryClient.invalidateQueries({ queryKey: ["incidents"] }),
        onError: () => {
          submittedRef.current = false;
        },
      },
    );
  }

  return (
    <article aria-label={`Approval review for ${incident.incident_id}`} className="flex min-w-0 flex-col rounded-lg border border-rule-standard bg-surface-inspector">
      <header className="flex flex-col gap-3 border-b border-rule-quiet p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <StatusBadge status="pending_human" label="Awaiting approval" />
          <Link
            href={`/incidents/${encodeURIComponent(incident.incident_id)}`}
            className="inline-flex items-center gap-1 text-xs font-medium text-text-secondary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
          >
            Open full investigation <ArrowUpRight aria-hidden className="size-3" />
          </Link>
        </div>
        <div className="flex flex-col gap-1">
          <h2 className="text-lg font-medium text-text-primary">{incident.service}</h2>
          <span className="font-mono text-xs text-text-muted">{incident.incident_id}</span>
        </div>
        <p className="text-sm text-text-secondary">{incident.alert_text}</p>
      </header>

      <div className="flex flex-col gap-6 p-4 sm:p-5">
        {typeof interrupt?.question === "string" && interrupt.question ? (
          <div className="border-l-2 border-semantic-human bg-surface-annotation px-4 py-3">
            <ProvenanceLabel kind="human" className="mb-1.5" />
            <p className="text-sm text-text-primary">{interrupt.question}</p>
          </div>
        ) : null}

        <section aria-label="Hypothesis" className="flex flex-col gap-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <ProvenanceLabel kind="model" />
            <span className="font-mono text-xs text-text-secondary">{confidence ? `${confidence} confidence` : "Confidence not recorded"}</span>
          </div>
          {hypothesis?.trim() ? <p className="text-sm leading-relaxed text-text-primary">{hypothesis}</p> : <UnavailableState variant="inline" reason="No hypothesis text was recorded on this investigation." />}
        </section>

        <section aria-label="Proposed action" className="flex flex-col gap-2">
          <h3 className="text-sm font-medium text-text-primary">Proposed action</h3>
          {actionRows.length ? (
            <KeyValueList layout="inline" rows={actionRows.map((row) => ({ label: row.label, value: row.value, mono: true }))} />
          ) : (
            <UnavailableState variant="inline" reason="No proposed action was recorded on this investigation." />
          )}
        </section>

        {recoveryRows.length ? (
          <section aria-label="Recovery criteria" className="flex flex-col gap-2">
            <h3 className="text-sm font-medium text-text-primary">Recovery criteria</h3>
            <KeyValueList layout="inline" rows={recoveryRows.map((row) => ({ label: row.label, value: row.value, mono: true }))} />
          </section>
        ) : null}

        <section aria-label="Evidence summary" className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Figure label="Evidence items" value={incident.evidence?.length ?? 0} />
          <Figure label="Evidence rounds" value={incident.evidence_rounds ?? 0} />
          <Figure label="Supported claims" value={incident.supported_claims?.length ?? 0} />
          <Figure label="Contradicted / missing" value={`${incident.contradicted_claims?.length ?? 0} / ${incident.missing_evidence?.length ?? 0}`} />
        </section>
        {(incident.contradicted_claims?.length ?? 0) > 0 || (incident.missing_evidence?.length ?? 0) > 0 ? (
          <div className="flex flex-col gap-2 rounded-md border border-semantic-insufficient/30 bg-semantic-insufficient/5 p-3">
            <span className="text-xs font-medium text-semantic-insufficient">Read before deciding</span>
            <ul className="flex list-disc flex-col gap-1 pl-4 text-xs text-text-secondary">
              {(incident.contradicted_claims ?? []).map((claim) => (
                <li key={`c-${claim}`}>Contradicted: {claim}</li>
              ))}
              {(incident.missing_evidence ?? []).map((item) => (
                <li key={`m-${item}`}>Missing evidence: {item}</li>
              ))}
            </ul>
          </div>
        ) : null}

        <section aria-label="Decision" className="flex flex-col gap-3 border-t border-rule-quiet pt-5">
          <label className="flex flex-col gap-1.5 text-sm">
            <span className="font-medium text-text-primary">
              Reason <span className="font-normal text-text-muted">(optional, sent with the decision)</span>
            </span>
            <Textarea value={reason} onChange={(event) => setReason(event.target.value)} rows={2} disabled={mutation.isPending || mutation.isSuccess} />
          </label>

          {mutation.isSuccess ? (
            <p role="status" className="text-sm text-text-secondary">
              Decision recorded by the backend. The queue will refresh.
            </p>
          ) : confirming ? (
            <div role="alertdialog" aria-label="Confirm decision" className="flex flex-col gap-3 rounded-md border border-rule-emphasized bg-surface-annotation p-3">
              <p className="text-sm text-text-primary">
                {confirming === "approved"
                  ? "Approve this action? The investigation resumes, executes the proposed action, and then runs its recovery check. In this backend build, action execution is simulated."
                  : "Reject this action? Your decision is recorded, the proposed action is skipped, and the investigation continues to its recovery check and postmortem."}
              </p>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant={confirming === "approved" ? "default" : "destructive"} disabled={mutation.isPending} onClick={() => submit(confirming)}>
                  {mutation.isPending ? "Submitting…" : confirming === "approved" ? "Confirm approval" : "Confirm rejection"}
                </Button>
                <Button size="sm" variant="ghost" disabled={mutation.isPending} onClick={() => setConfirming(null)}>
                  Cancel
                </Button>
              </div>
            </div>
          ) : (
            <div className="flex flex-wrap gap-2">
              <Button size="sm" onClick={() => setConfirming("approved")}>
                Approve…
              </Button>
              <Button size="sm" variant="destructive" onClick={() => setConfirming("rejected")}>
                Reject…
              </Button>
            </div>
          )}
          {mutation.isError ? <UnavailableState variant="inline" reason={decisionErrorCopy(mutation.error)} /> : null}
        </section>
      </div>
    </article>
  );
}

function Figure({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="flex flex-col gap-1 border-t border-rule-standard pt-2">
      <span className="font-mono text-base tabular-nums text-text-primary">{value}</span>
      <span className="font-mono text-[0.625rem] uppercase tracking-[0.1em] text-text-muted">{label}</span>
    </div>
  );
}
