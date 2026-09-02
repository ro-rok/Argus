"use client";

import { useEffect } from "react";
import { MetaLabel } from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { EmptyState } from "@/components/primitives/states";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import type { IncidentPresentationProjection } from "@/lib/investigation/projection-types";
import { FIELD_LANE_BY_ID, laneForTimelineEntry } from "@/lib/investigation/field-lanes";
import { cn } from "@/lib/utils";
import { Map as MapIcon } from "lucide-react";

/**
 * Phase 2 mobile: a single readable VERTICAL chronological rail — record
 * above record — never a shrunk horizontal desktop field. Selecting a
 * record opens it in the Inspector, which sits in normal document flow just
 * below this rail. The observation frontier is the end of the rail plus an
 * explicit closing line; nothing after it is rendered.
 */
export function MobileChronologyRail({
  projection,
  isHistorical,
  frontierLabel,
  selectedRecordId,
  onSelectRecord,
  className,
}: {
  projection: IncidentPresentationProjection;
  isHistorical: boolean;
  frontierLabel: string;
  selectedRecordId: string | null;
  onSelectRecord: (id: string | null) => void;
  className?: string;
}) {
  const { isEngineering } = usePresentationMode();
  const timeline = projection.timeline;

  useEffect(() => {
    if (selectedRecordId && !timeline.some((entry) => entry.id === selectedRecordId)) {
      onSelectRecord(null);
    }
  }, [selectedRecordId, timeline, onSelectRecord]);

  if (timeline.length === 0) {
    return (
      <div className={className}>
        <MetaLabel className="mb-3" as="h3">Chronological rail</MetaLabel>
        <EmptyState icon={<MapIcon className="size-6" />} title="No records yet" description="The rail forms as ARGUS records each step." />
      </div>
    );
  }

  return (
    <div className={cn("flex min-w-0 flex-col gap-2", className)}>
      <MetaLabel as="h3">Chronological rail</MetaLabel>
      <ol className="relative ml-1 flex flex-col border-l border-rule-standard pl-4" aria-label="Investigation records, earliest first">
        {timeline.map((entry) => {
          const laneDef = FIELD_LANE_BY_ID[laneForTimelineEntry(entry)];
          const selected = entry.id === selectedRecordId;
          return (
            <li key={entry.id} className="relative pb-3 last:pb-0">
              <span
                aria-hidden
                className={cn(
                  "absolute -left-[1.3125rem] top-1.5 size-2 rounded-[1px]",
                  laneDef.id === "human_boundary" ? "bg-semantic-human" : "bg-text-secondary",
                )}
              />
              <button
                type="button"
                aria-pressed={selected}
                onClick={() => onSelectRecord(selected ? null : entry.id)}
                className={cn(
                  "flex w-full flex-col gap-1 rounded-md border px-3 py-2 text-left transition-colors",
                  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
                  selected ? "border-border-strong bg-surface-selected" : "border-rule-quiet bg-surface-field",
                )}
              >
                <span className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[0.625rem] uppercase tracking-[0.1em] text-text-muted">
                    {laneDef.code} · {laneDef.label}
                  </span>
                  <span className="flex items-center gap-2">
                    <span className="font-mono text-[0.625rem] text-text-muted">#{entry.sequence}</span>
                    <StatusBadge status={entry.status} />
                  </span>
                </span>
                <span className="text-sm font-medium text-text-primary">{entry.title}</span>
                <span className="text-xs text-text-muted">{entry.summary}</span>
                {entry.historicalUnavailableReason ? (
                  <span className="font-mono text-[0.6875rem] italic text-text-muted">{entry.historicalUnavailableReason}</span>
                ) : null}
                {isEngineering ? (
                  <span className="font-mono text-[0.625rem] text-text-muted">
                    {entry.phaseOrEventType}
                    {entry.nodeName ? ` · ${entry.nodeName}` : ""}
                  </span>
                ) : null}
              </button>
            </li>
          );
        })}
      </ol>
      <p
        className={cn(
          "ml-1 border-l-2 pl-4 font-mono text-[0.625rem] uppercase tracking-[0.14em]",
          isHistorical ? "border-semantic-human text-semantic-human" : "border-text-secondary/60 text-text-muted",
        )}
      >
        {frontierLabel}
        {isHistorical ? " · later records withheld at this cursor" : ""}
      </p>
    </div>
  );
}
