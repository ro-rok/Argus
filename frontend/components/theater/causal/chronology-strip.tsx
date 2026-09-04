"use client";

import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import type { TimelineEntryPresentation } from "@/lib/investigation/projection-types";
import { laneForTimelineEntry, FIELD_LANE_BY_ID } from "@/lib/investigation/field-lanes";
import { cn } from "@/lib/utils";

/**
 * The exact, DOM, keyboard-first chronology control that owns the scrub
 * cursor. It is the canonical accessible equivalent of the Causal Field:
 * `role="list"` named "Investigation timeline", one `role="listitem"` button
 * per record in sequence, click sets the cursor (clicking the last record
 * returns to the live tip / replay tip). This mirrors the previous
 * `TimelinePanel` interaction contract exactly — only the presentation is
 * compacted into a horizontal, scrubber-style strip that coordinates with
 * the field above it.
 */
export function ChronologyStrip({
  entries,
  className,
}: {
  entries: TimelineEntryPresentation[];
  className?: string;
}) {
  const { isEngineering } = usePresentationMode();
  const cursorIndex = useInvestigationTheaterStore((state) => state.cursorIndex);
  const setCursorIndex = useInvestigationTheaterStore((state) => state.setCursorIndex);

  if (entries.length === 0) {
    return (
      <p className={cn("font-mono text-xs text-text-muted", className)}>
        No recorded steps yet.
      </p>
    );
  }

  const effectiveCursor = cursorIndex ?? entries.length - 1;

  return (
    <div
      className={cn("flex gap-1 overflow-x-auto pb-1", className)}
      role="list"
      aria-label="Investigation timeline"
    >
      {entries.map((entry, index) => {
        const isCurrent = index === effectiveCursor;
        const isPast = index < effectiveCursor;
        const laneDef = FIELD_LANE_BY_ID[laneForTimelineEntry(entry)];
        return (
          <button
            key={entry.id}
            type="button"
            role="listitem"
            aria-current={isCurrent ? "step" : undefined}
            onClick={() => setCursorIndex(index === entries.length - 1 ? null : index)}
            title={`${entry.title} — ${entry.summary}`}
            className={cn(
              "relative flex min-w-[7.5rem] max-w-[11rem] shrink-0 flex-col gap-1 rounded-md border px-2.5 py-2 text-left",
              "transition-colors duration-[var(--motion-control)] ease-[var(--ease-instrument)]",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
              isCurrent
                ? "border-border-strong bg-surface-selected"
                : isPast
                  ? "border-rule-quiet bg-surface-field hover:border-rule-standard"
                  : "border-rule-quiet bg-surface-field opacity-55 hover:opacity-80",
            )}
          >
            <span className="flex items-center gap-1.5">
              <span className="font-mono text-[0.625rem] uppercase tracking-[0.1em] text-text-muted">
                {laneDef.code}
              </span>
              <span className="font-mono text-[0.625rem] text-text-muted">#{entry.sequence}</span>
            </span>
            <span className="truncate text-xs font-medium text-text-primary">{entry.title}</span>
            <span className="truncate text-[0.6875rem] text-text-muted">{entry.summary}</span>
            {entry.historicalUnavailableReason ? (
              <span className="truncate font-mono text-[0.625rem] italic text-text-muted">
                {entry.historicalUnavailableReason}
              </span>
            ) : null}
            {isEngineering ? (
              <span className="truncate font-mono text-[0.625rem] text-text-muted">
                {entry.phaseOrEventType}
                {entry.nodeName ? ` · ${entry.nodeName}` : ""}
              </span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
