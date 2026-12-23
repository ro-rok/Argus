"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState, type ReactNode } from "react";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import { StatMeasure } from "@/components/primitives/stat-measure";
import { EmptyState } from "@/components/primitives/states";
import { UnavailableState } from "@/components/status/unavailable-state";
import { StatusBadge } from "@/components/status/status-badge";
import { useInvestigationIndex } from "@/lib/hooks/use-investigation-index";
import { useIncidentCorpus } from "@/lib/hooks/use-incident-corpus";
import { useHasMounted } from "@/lib/hooks/use-has-mounted";
import { countLiveStatuses } from "@/lib/workspace/investigation-index";
import { STATUS_LABELS, type StatusValue } from "@/lib/design/semantics";
import type { IncidentCorpusEntry } from "@/lib/incidents/corpus";
import { cn } from "@/lib/utils";
import { InvestigationResults, InvestigationResultsSkeleton } from "./investigation-results";
import { Panel, SearchField } from "./workspace-ui";

/**
 * The investigation dashboard. Every number on it is a count over real
 * records: live investigations from the backend and the accepted replay
 * corpus. When the backend is unreachable, live figures render as an
 * explicit "unavailable" rather than as zeros.
 */
export function DashboardView() {
  const index = useInvestigationIndex();
  const counts = useMemo(() => countLiveStatuses(index.entries), [index.entries]);
  const liveReady = index.live.state === "ready";
  const liveEntries = index.entries.filter((entry) => entry.source === "live");
  const attention = liveEntries.filter((entry) => entry.statusGroup === "awaiting_approval" || entry.statusGroup === "active");
  // Awaiting a human decision first: it is the only state blocked on a person.
  attention.sort((a, b) => Number(b.statusGroup === "awaiting_approval") - Number(a.statusGroup === "awaiting_approval"));
  const recent = liveEntries.slice(0, 6);

  return (
    <div className="flex flex-col gap-6 pb-20">
      <QuickSearch />

      <section aria-label="Workspace summary" className="grid grid-cols-1 gap-6 rounded-lg border border-rule-standard bg-surface-field p-4 sm:p-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,3fr)]">
        <MetricGroup
          title="Live investigations"
          note={
            index.live.state === "unconfigured" || index.live.state === "error"
              ? "Unavailable: the backend could not be reached."
              : index.live.state === "loading"
                ? "Loading…"
                : `${counts.total} tracked by the backend`
          }
          className="grid-cols-2 sm:grid-cols-4"
        >
          <MetricLink href="/investigate?source=live&status=active" label="In progress" value={liveReady ? counts.active : "—"} />
          <MetricLink
            href="/approvals"
            label="Awaiting approval"
            value={liveReady ? counts.awaitingApproval : "—"}
            caption={liveReady && counts.awaitingApproval > 0 ? "Blocked on a human decision" : undefined}
          />
          <MetricLink href="/investigate?source=live&status=escalated" label="Escalated" value={liveReady ? counts.escalated : "—"} />
          <MetricLink href="/investigate?source=live&status=failed" label="Failed" value={liveReady ? counts.failed : "—"} tone={liveReady && counts.failed > 0 ? "failed" : "default"} />
        </MetricGroup>
        <CorpusMetrics />
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_25rem] lg:items-start">
        <div className="flex min-w-0 flex-col gap-6">
          <Panel
            title="Needs attention"
            count={liveReady ? attention.length : null}
            description="Live investigations awaiting a human approval decision, then those still running."
          >
            {index.live.state === "loading" ? (
              <InvestigationResultsSkeleton rows={2} />
            ) : index.live.state === "unconfigured" || index.live.state === "error" ? (
              <UnavailableState reason={index.live.reason} className="border-x-0 border-b-0" />
            ) : attention.length === 0 ? (
              <EmptyState
                className="border-y-0 py-10"
                icon={<CheckCircle2 className="size-6" />}
                title="Nothing needs attention"
                description="No live investigation is awaiting a decision or still running."
              />
            ) : (
              <InvestigationResults entries={attention} dense aria-label="Investigations needing attention" />
            )}
          </Panel>

          <Panel
            title="Recent live investigations"
            count={liveReady ? counts.total : null}
            actions={
              liveReady && counts.total > 0 ? (
                <Link href="/investigate?source=live" className="inline-flex items-center gap-1 text-xs font-medium text-text-secondary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
                  View all <ArrowRight aria-hidden className="size-3" />
                </Link>
              ) : null
            }
          >
            {index.live.state === "loading" ? (
              <InvestigationResultsSkeleton rows={3} />
            ) : index.live.state === "unconfigured" || index.live.state === "error" ? (
              <UnavailableState reason="Recent live investigations will appear here once the backend is reachable." className="border-x-0 border-b-0" />
            ) : recent.length === 0 ? (
              <EmptyState
                className="border-y-0 py-10"
                title="No live investigations yet"
                description="Investigations you start from a real alert appear here, newest first."
                action={
                  <Link href="/investigate" className="text-sm font-medium text-text-primary underline underline-offset-4">
                    Start an investigation
                  </Link>
                }
              />
            ) : (
              <InvestigationResults entries={recent} aria-label="Recent live investigations" />
            )}
          </Panel>
        </div>

        <AcceptedReplaysPanel />
      </div>
    </div>
  );
}

function QuickSearch() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const go = (value: string) => {
    const trimmed = value.trim();
    router.push(trimmed ? `/investigate?q=${encodeURIComponent(trimmed)}` : "/investigate");
  };
  return (
    <form
      role="search"
      aria-label="Quick investigation search"
      className="flex flex-col gap-2 sm:flex-row sm:items-center"
      onSubmit={(event) => {
        event.preventDefault();
        go(query);
      }}
    >
      <SearchField
        className="flex-1"
        label="Search investigations"
        value={query}
        onChange={setQuery}
        placeholder="Search investigations by ID, service, alert text, or fault class"
        hint="Enter"
      />
      <Link
        href="/investigate"
        className="inline-flex h-10 shrink-0 items-center justify-center gap-1.5 rounded-md border border-rule-standard px-3 text-sm font-medium text-text-secondary transition-colors hover:border-rule-emphasized hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
      >
        Advanced search
      </Link>
    </form>
  );
}

function MetricGroup({ title, note, children, className }: { title: string; note: string; children: ReactNode; className?: string }) {
  return (
    <div className="flex min-w-0 flex-col gap-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-sm font-medium text-text-primary">{title}</h2>
        <span className="text-xs text-text-muted">{note}</span>
      </div>
      <div className={cn("grid gap-x-5 gap-y-4", className)}>{children}</div>
    </div>
  );
}

function MetricLink({
  href,
  label,
  value,
  caption,
  tone = "default",
}: {
  href: string;
  label: string;
  value: ReactNode;
  caption?: string;
  tone?: "default" | "supported" | "insufficient" | "failed";
}) {
  return (
    <Link href={href} className="group rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
      <StatMeasure label={label} value={value} caption={caption} tone={tone} className="transition-colors group-hover:border-text-secondary" />
    </Link>
  );
}

function CorpusMetrics() {
  const hasMounted = useHasMounted();
  const corpus = useIncidentCorpus();
  const entries = corpus.results.flatMap((result) => (result.status === "available" ? [result.entry] : []));
  const ready = hasMounted && !corpus.isLoading && !corpus.isError;
  const passed = entries.filter((entry) => entry.overallPass === true).length;
  const faultClasses = new Set(entries.flatMap((entry) => (entry.faultClass.available ? [entry.faultClass.value.id] : []))).size;

  return (
    <MetricGroup
      title="Accepted replay corpus"
      note={!hasMounted || corpus.isLoading ? "Loading…" : corpus.isError ? "Unavailable: corpus artifacts did not load." : "Real chaos incidents, hash-verified"}
      className="grid-cols-3"
    >
      <MetricLink href="/investigate?source=replay" label="Accepted" value={ready ? entries.length : "—"} />
      <MetricLink
        href="/incidents"
        label="Passed evaluation"
        value={ready ? `${passed}/${entries.length}` : "—"}
        caption={ready ? "Accepted evaluator verdict" : undefined}
      />
      <MetricLink href="/incidents?view=fault-classes" label="Fault classes" value={ready ? faultClasses : "—"} />
    </MetricGroup>
  );
}

/** Each accepted replay with the evaluator's verdict and, where an accepted
 * falsification report exists, the semantic-grounding status of its
 * failure-mechanism claim -- the findings an operator should know about. */
function AcceptedReplaysPanel() {
  const hasMounted = useHasMounted();
  const corpus = useIncidentCorpus();
  const entries = corpus.results.flatMap((result) => (result.status === "available" ? [result.entry] : []));

  return (
    <Panel
      title="Accepted replays"
      count={hasMounted && !corpus.isLoading ? entries.length : null}
      description="Evaluated against ground truth. Flags come from accepted evaluator artifacts only."
      actions={
        <Link href="/incidents" className="inline-flex items-center gap-1 text-xs font-medium text-text-secondary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
          Corpus <ArrowRight aria-hidden className="size-3" />
        </Link>
      }
    >
      {!hasMounted || corpus.isLoading ? (
        <InvestigationResultsSkeleton rows={5} />
      ) : corpus.isError ? (
        <UnavailableState reason="The accepted showcase artifacts could not be loaded." className="border-x-0 border-b-0" />
      ) : (
        <ul aria-label="Accepted replays" className="divide-y divide-rule-quiet">
          {entries.map((entry) => (
            <li key={entry.incidentId}>
              <ReplayRow entry={entry} />
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function ReplayRow({ entry }: { entry: IncidentCorpusEntry }) {
  const semantic = entry.semanticGroundingStatus.available ? entry.semanticGroundingStatus.value : null;
  const semanticLabel = semantic ? (STATUS_LABELS[semantic as StatusValue] ?? semantic) : null;
  return (
    <Link
      href={entry.theaterHref}
      className="group flex flex-col gap-1.5 px-4 py-3 transition-colors hover:bg-surface-hover focus-visible:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-xs text-text-muted">{entry.incidentId}</span>
        <span
          className={cn(
            "text-xs font-medium",
            entry.overallPass === true ? "text-semantic-supported" : entry.overallPass === false ? "text-semantic-failed" : "text-text-muted",
          )}
        >
          {entry.overallPass === null ? "Not evaluated" : entry.overallPass ? "Passed" : "Failed"}
        </span>
      </div>
      <span className="line-clamp-2 text-sm text-text-primary">{entry.title.replace(/^REAL-INC-\d+:\s*/, "")}</span>
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[0.6875rem] text-text-muted">
        {entry.faultClass.available ? <span>{entry.faultClass.value.label}</span> : null}
        {semanticLabel ? (
          <>
            <span aria-hidden>·</span>
            <span className="inline-flex items-center gap-1.5">
              Mechanism claim (V3)
              <StatusBadge status={semantic!} label={semanticLabel} className="py-0 text-[0.625rem]" />
            </span>
          </>
        ) : null}
      </div>
    </Link>
  );
}
