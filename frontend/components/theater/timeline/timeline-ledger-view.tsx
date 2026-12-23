"use client";

import { useMemo, useState } from "react";
import { ChevronDown, History } from "lucide-react";
import { EmptyState } from "@/components/primitives/states";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { SearchField } from "@/components/workspace/workspace-ui";
import type { IncidentPresentationProjection, TimelineEntryPresentation } from "@/lib/investigation/projection-types";
import { formatRelativeMs, humanizeField } from "@/lib/workspace/evidence-analysis";
import { filterTimeline, timelineFacets, type TimelineFilters } from "@/lib/workspace/workspace-views";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import { cn } from "@/lib/utils";

const EMPTY_FILTERS: TimelineFilters = { actor: "", phase: "", query: "", withEvidenceOnly: false };

/** Maps a raw event status onto the canonical vocabulary for the badge.
 * Unknown statuses fail safe to "not assessable" (gray), never to a
 * positive-looking colour. */
function statusRole(status: string): string {
  const value = status.toLowerCase();
  if (["completed", "ok", "succeeded", "success", "received", "recorded", "observed"].includes(value)) return "completed";
  if (["failed", "error", "rejected", "tool_query_contract_rejected"].includes(value)) return "failed";
  if (["running", "started", "in_progress"].includes(value)) return "running";
  if (["pending_human", "awaiting_approval", "escalated"].includes(value)) return "pending_human";
  if (["retrieved"].includes(value)) return "retrieved";
  return "not_assessable";
}

/**
 * The investigation as an event ledger: every timeline record in order,
 * filterable by actor and phase, with its evidence links. "View as of here"
 * moves the same playback cursor the Investigation view uses, so the whole
 * Theater (briefing, evidence, report) re-renders at that point in time.
 */
export function TimelineLedgerView({ projection, isHistorical }: { projection: IncidentPresentationProjection; isHistorical: boolean }) {
  const { isEngineering } = usePresentationMode();
  const setCursorIndex = useInvestigationTheaterStore((state) => state.setCursorIndex);
  const jumpToLive = useInvestigationTheaterStore((state) => state.jumpToLive);
  const selectEvidence = useInvestigationTheaterStore((state) => state.selectEvidence);
  const setView = useInvestigationTheaterStore((state) => state.setView);

  const [filters, setFilters] = useState<TimelineFilters>(EMPTY_FILTERS);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  const entries = projection.timeline;
  const facets = useMemo(() => timelineFacets(entries), [entries]);
  const visible = useMemo(() => filterTimeline(entries, filters), [entries, filters]);
  const evidenceOrdinal = useMemo(() => new Map(projection.evidence.map((item, index) => [item.evidenceId, index + 1])), [projection.evidence]);
  const filtered = filters.actor || filters.phase || filters.query || filters.withEvidenceOnly;

  if (entries.length === 0) {
    return <EmptyState title="No timeline records yet" description="Records appear here as the investigation emits events." />;
  }

  const toggle = (id: string) =>
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  return (
    <div className="flex min-w-0 flex-col gap-4">
      {isHistorical ? (
        <div role="status" className="flex flex-col gap-2 border-l-2 border-semantic-insufficient bg-surface-annotation px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-sm text-text-secondary">
            Showing records up to sequence {entries[entries.length - 1].sequence}. Later records are hidden while you view this earlier point.
          </p>
          <Button variant="outline" size="sm" onClick={jumpToLive}>
            Show latest
          </Button>
        </div>
      ) : null}

      <div className="flex flex-col gap-3 rounded-lg border border-rule-standard bg-surface-field p-3 sm:p-4">
        <SearchField label="Search timeline" value={filters.query} onChange={(query) => setFilters((current) => ({ ...current, query }))} placeholder="Search titles, summaries, nodes" />
        <div className="flex flex-wrap items-center gap-2">
          <FacetSelect label="Actor" value={filters.actor} options={facets.actors} onChange={(actor) => setFilters((current) => ({ ...current, actor }))} />
          <FacetSelect label="Phase" value={filters.phase} options={facets.phases} onChange={(phase) => setFilters((current) => ({ ...current, phase }))} />
          <label className="inline-flex cursor-pointer items-center gap-2 px-1 text-xs text-text-secondary">
            <input
              type="checkbox"
              checked={filters.withEvidenceOnly}
              onChange={(event) => setFilters((current) => ({ ...current, withEvidenceOnly: event.target.checked }))}
              className="size-3.5 accent-[var(--text-primary)]"
            />
            With evidence only
          </label>
          <span className="ml-auto font-mono text-xs tabular-nums text-text-muted" aria-live="polite">
            {visible.length} of {entries.length}
          </span>
          {filtered ? (
            <Button variant="ghost" size="xs" onClick={() => setFilters(EMPTY_FILTERS)}>
              Reset
            </Button>
          ) : null}
        </div>
      </div>

      {visible.length === 0 ? (
        <EmptyState title="No records match" description="Clear a filter to see more of the timeline." />
      ) : (
        <ol aria-label="Event ledger" className="relative flex flex-col rounded-lg border border-rule-standard bg-surface-field">
          {visible.map((entry) => {
            const index = entries.indexOf(entry);
            const isLast = index === entries.length - 1;
            const open = expanded.has(entry.id);
            return (
              <li key={entry.id} className="grid grid-cols-[3.25rem_minmax(0,1fr)] gap-3 border-b border-rule-quiet px-3 py-3 last:border-b-0 sm:grid-cols-[4rem_5rem_minmax(0,1fr)] sm:px-4">
                <span className="pt-0.5 font-mono text-[0.6875rem] tabular-nums text-text-muted">seq {entry.sequence}</span>
                <span className="hidden pt-0.5 font-mono text-[0.6875rem] tabular-nums text-text-muted sm:inline">{formatRelativeMs(entry.timestampRelativeMs) ?? "—"}</span>
                <div className="flex min-w-0 flex-col gap-1.5">
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                    <span className="rounded-sm border border-rule-standard px-1.5 py-px font-mono text-[0.625rem] uppercase tracking-[0.08em] text-text-secondary">
                      {humanizeField(entry.phaseOrEventType.replace(/\./g, " "))}
                    </span>
                    <span className="font-mono text-[0.6875rem] text-text-muted">{entry.actor}</span>
                    {entry.status ? <StatusBadge status={statusRole(entry.status)} label={entry.status} className="py-0 text-[0.625rem]" /> : null}
                  </div>
                  <button
                    type="button"
                    aria-expanded={open}
                    onClick={() => toggle(entry.id)}
                    className="group flex w-full items-start justify-between gap-3 rounded-sm text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
                  >
                    <span className="text-sm font-medium text-text-primary">{entry.title}</span>
                    <ChevronDown aria-hidden className={cn("mt-0.5 size-4 shrink-0 text-text-muted transition-transform duration-200", open && "rotate-180")} />
                  </button>
                  <p className={cn("text-sm leading-relaxed break-words text-text-secondary", !open && "line-clamp-2")}>{entry.summary}</p>
                  {open ? <RecordDetail entry={entry} isEngineering={isEngineering} /> : null}
                  <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                    {entry.evidenceIds.map((id) => (
                      <button
                        key={id}
                        type="button"
                        onClick={() => {
                          selectEvidence(id);
                          setView("evidence");
                        }}
                        aria-label={`Open evidence ${evidenceOrdinal.has(id) ? `E${evidenceOrdinal.get(id)}` : id}`}
                        className="rounded-sm border border-rule-standard px-1.5 py-px font-mono text-[0.6875rem] text-text-secondary transition-colors hover:border-rule-emphasized hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
                      >
                        {evidenceOrdinal.has(id) ? `E${evidenceOrdinal.get(id)}` : id}
                      </button>
                    ))}
                    {/* The last visible record is already the current point. */}
                    {!isLast ? (
                      <Button variant="ghost" size="xs" className="ml-auto" onClick={() => setCursorIndex(index)}>
                        <History aria-hidden />
                        View as of here
                      </Button>
                    ) : null}
                  </div>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}

function RecordDetail({ entry, isEngineering }: { entry: TimelineEntryPresentation; isEngineering: boolean }) {
  return (
    <dl className="grid grid-cols-[minmax(6rem,auto)_minmax(0,1fr)] gap-x-4 gap-y-1.5 rounded-md border border-rule-quiet bg-surface-annotation p-3 font-mono text-xs">
      <dt className="text-text-muted">Node</dt>
      <dd className="break-words text-text-secondary">{entry.nodeName ?? "Not recorded"}</dd>
      <dt className="text-text-muted">Provenance</dt>
      <dd className="break-words text-text-secondary">{entry.provenanceClass}</dd>
      {entry.occurredAt ? (
        <>
          <dt className="text-text-muted">Recorded at</dt>
          <dd className="break-words text-text-secondary">{entry.occurredAt}</dd>
        </>
      ) : null}
      {entry.historicalUnavailableReason ? (
        <>
          <dt className="text-text-muted">Unavailable</dt>
          <dd className="break-words text-text-secondary">{entry.historicalUnavailableReason}</dd>
        </>
      ) : null}
      {isEngineering && entry.raw ? (
        <>
          <dt className="text-text-muted">Raw</dt>
          <dd className="min-w-0">
            <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words text-[0.6875rem] text-text-secondary">{JSON.stringify(entry.raw, null, 2)}</pre>
          </dd>
        </>
      ) : null}
    </dl>
  );
}

function FacetSelect({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: { value: string; count: number }[];
  onChange: (value: string) => void;
}) {
  return (
    <label className="relative inline-flex items-center">
      <span className="sr-only">{label}</span>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={cn(
          "h-8 max-w-52 appearance-none rounded-md border bg-surface-annotation pl-2.5 pr-7 text-xs font-medium transition-colors hover:border-rule-emphasized focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
          value ? "border-rule-emphasized text-text-primary" : "border-rule-standard text-text-secondary",
        )}
      >
        <option value="">Any {label.toLowerCase()}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.value} ({option.count})
          </option>
        ))}
      </select>
      <ChevronDown aria-hidden className="pointer-events-none absolute right-2 size-3.5 text-text-muted" />
    </label>
  );
}
