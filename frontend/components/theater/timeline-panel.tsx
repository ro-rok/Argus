"use client";

import { CardTitle, IdentifierLabel } from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { EmptyState } from "@/components/primitives/states";
import { FadeInNewData } from "@/components/motion/primitives";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import type { TimelineEntryPresentation } from "@/lib/investigation/projection-types";
import { cn } from "@/lib/utils";
import { History } from "lucide-react";

export function TimelinePanel({ entries, className }: { entries: TimelineEntryPresentation[]; className?: string }) {
  const { isEngineering } = usePresentationMode();
  const cursorIndex = useInvestigationTheaterStore((state) => state.cursorIndex);
  const setCursorIndex = useInvestigationTheaterStore((state) => state.setCursorIndex);

  if (entries.length === 0) {
    return (
      <EmptyState
        icon={<History className="size-6" />}
        title="No timeline events yet"
        description="This investigation has not produced any recorded steps yet."
        className={className}
      />
    );
  }

  const effectiveCursor = cursorIndex ?? entries.length - 1;

  return (
    <div className={cn("flex flex-col gap-1", className)} role="list" aria-label="Investigation timeline">
      {entries.map((entry, index) => {
        const isCurrent = index === effectiveCursor;
        const isPast = index < effectiveCursor;
        return (
          <button
            key={entry.id}
            type="button"
            role="listitem"
            onClick={() => setCursorIndex(index === entries.length - 1 ? null : index)}
            className={cn(
              "flex flex-col gap-1 rounded-md border px-3 py-2 text-left transition-colors",
              isCurrent ? "border-border-strong bg-surface" : "border-transparent hover:border-border-subtle",
              !isPast && !isCurrent && "opacity-50",
            )}
          >
            <div className="flex items-center justify-between gap-3">
              <span className="text-sm font-medium text-text-primary">{entry.title}</span>
              <StatusBadge status={entry.status} />
            </div>
            <span className="text-sm text-text-muted">{entry.summary}</span>
            {entry.historicalUnavailableReason ? (
              <span className="font-mono text-xs italic text-text-muted">{entry.historicalUnavailableReason}</span>
            ) : null}
            {isEngineering ? (
              <FadeInNewData motionKey={`${entry.id}-meta`}>
                <div className="mt-1 flex flex-wrap items-center gap-3 border-t border-border-subtle pt-1.5">
                  <IdentifierLabel>seq {entry.sequence}</IdentifierLabel>
                  <IdentifierLabel>{entry.phaseOrEventType}</IdentifierLabel>
                  {entry.nodeName ? <IdentifierLabel>{entry.nodeName}</IdentifierLabel> : null}
                  {entry.occurredAt ? <IdentifierLabel>{entry.occurredAt}</IdentifierLabel> : null}
                  <span className="text-xs inline-block first-letter:uppercase text-text-muted">{entry.provenanceClass}</span>
                </div>
              </FadeInNewData>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}

export function TimelinePanelHeading() {
  return <CardTitle>Timeline</CardTitle>;
}
