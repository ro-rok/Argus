"use client";

import { useRef, type KeyboardEvent } from "react";
import { useTimelinePlayback } from "@/lib/hooks/use-timeline-playback";
import type { IncidentPresentationProjection, Maybe } from "@/lib/investigation/projection-types";
import type { EventStreamConnectionState } from "@/lib/investigation/event-stream";
import type { EvidenceGraphProjection } from "@/lib/investigation/evidence-graph-types";
import type { IncidentRecordDTO } from "@/lib/investigation/incident-types";
import { THEATER_VIEWS, useInvestigationTheaterStore, type TheaterView } from "@/stores/investigation-theater";
import { cn } from "@/lib/utils";
import { IncidentSpine } from "./causal/incident-spine";
import { TheaterWorkspace } from "./causal/theater-workspace";
import { type ApprovalMutationHandlers } from "./approval-panel";
import { EvidenceGraphView } from "./evidence-graph/evidence-graph-view";
import { EvidenceAnalysisView } from "./evidence-analysis/evidence-analysis-view";
import { InvestigationReportView } from "./report/investigation-report-view";
import { IncidentBriefing } from "./incident-briefing";
import { TimelineLedgerView } from "./timeline/timeline-ledger-view";
import { ForensicReviewView } from "./forensics/forensic-review-view";

const THEATER_VIEW_LABELS: Record<TheaterView, string> = {
  investigation: "Investigation",
  timeline: "Timeline",
  evidence: "Evidence",
  evidence_graph: "Evidence Graph",
  forensics: "Forensics",
  report: "Report",
};

const CONNECTION_STATE_LABELS: Record<EventStreamConnectionState, string> = {
  unavailable: "Live updates unavailable",
  connecting: "Connecting…",
  open: "Live",
  closed: "Stream closed",
  error: "Reconnecting…",
};

export interface InvestigationTheaterProps {
  projection: IncidentPresentationProjection;
  /** Presentation context only. The displayed lifecycle always comes from
   * `projection`, never from a second live-tip or complete-replay path. */
  isHistorical?: boolean;
  connectionState?: EventStreamConnectionState;
  approvalMutation?: ApprovalMutationHandlers;
  /** M10.4: derived from the same source data as `projection` (see
   * `lib/investigation/evidence-graph-projection.ts`) -- never a second
   * fetch/reducer. */
  evidenceGraph: Maybe<EvidenceGraphProjection>;
  /** Live sources only: the same `IncidentRecordDTO` snapshot the live
   * adapter already holds, so the report can show the backend's own
   * supported/contradicted/missing lists without a second fetch. */
  liveSnapshot?: IncidentRecordDTO | null;
}

export function InvestigationTheater({
  projection,
  isHistorical = false,
  connectionState,
  approvalMutation,
  evidenceGraph,
  liveSnapshot,
}: InvestigationTheaterProps) {
  const view = useInvestigationTheaterStore((state) => state.view);
  const setView = useInvestigationTheaterStore((state) => state.setView);
  useTimelinePlayback(projection.timeline.length);

  const lastSeq = projection.timeline.length > 0 ? projection.timeline[projection.timeline.length - 1].sequence : null;
  const asOfLabel =
    lastSeq === null ? null : isHistorical ? `As of seq ${lastSeq}` : `Latest available · seq ${lastSeq}`;
  const connectionStateLabel =
    projection.source === "live" && connectionState ? CONNECTION_STATE_LABELS[connectionState] : null;

  const counts: Partial<Record<TheaterView, number>> = {
    timeline: projection.timeline.length,
    evidence: projection.evidence.length,
  };

  return (
    <div className="flex flex-col gap-5">
      <IncidentSpine
        projection={projection}
        isHistorical={isHistorical}
        connectionStateLabel={connectionStateLabel}
        asOfLabel={asOfLabel}
      />

      <IncidentBriefing projection={projection} evidenceGraph={evidenceGraph} />

      <TheaterTabs view={view} onChange={setView} counts={counts} />

      {THEATER_VIEWS.map((candidate) => (
        <div
          key={candidate}
          id={`theater-tabpanel-${candidate}`}
          role="tabpanel"
          aria-labelledby={`theater-tab-${candidate}`}
          hidden={view !== candidate}
          tabIndex={-1}
          className="min-w-0 focus-visible:outline-none"
        >
          {view === candidate ? (
            candidate === "investigation" ? (
              <TheaterWorkspace projection={projection} isHistorical={isHistorical} approvalMutation={approvalMutation} />
            ) : candidate === "timeline" ? (
              <TimelineLedgerView projection={projection} isHistorical={isHistorical} />
            ) : candidate === "forensics" ? (
              <ForensicReviewView projection={projection} isHistorical={isHistorical} />
            ) : candidate === "evidence" ? (
              <EvidenceAnalysisView projection={projection} evidenceGraph={evidenceGraph} isHistorical={isHistorical} />
            ) : candidate === "evidence_graph" ? (
              <EvidenceGraphView graph={evidenceGraph} projection={projection} />
            ) : (
              <InvestigationReportView projection={projection} evidenceGraph={evidenceGraph} isHistorical={isHistorical} liveSnapshot={liveSnapshot} />
            )
          ) : null}
        </div>
      ))}
    </div>
  );
}

/** WAI-ARIA tabs with automatic activation: Arrow keys move and select,
 * Home/End jump to the ends. Sticky under the top navigation so switching
 * surfaces never needs a scroll back up. */
function TheaterTabs({
  view,
  onChange,
  counts,
}: {
  view: TheaterView;
  onChange: (view: TheaterView) => void;
  counts: Partial<Record<TheaterView, number>>;
}) {
  const refs = useRef<Partial<Record<TheaterView, HTMLButtonElement | null>>>({});

  function onKeyDown(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    let next = -1;
    if (event.key === "ArrowRight") next = (index + 1) % THEATER_VIEWS.length;
    else if (event.key === "ArrowLeft") next = (index - 1 + THEATER_VIEWS.length) % THEATER_VIEWS.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = THEATER_VIEWS.length - 1;
    if (next < 0) return;
    event.preventDefault();
    const target = THEATER_VIEWS[next];
    onChange(target);
    refs.current[target]?.focus();
  }

  return (
    <div className="sticky top-14 z-30 -mx-4 border-b border-rule-standard bg-bg-base/95 px-4 backdrop-blur-sm sm:-mx-6 sm:px-6 lg:-mx-8 lg:px-8" data-print-hide>
      <div role="tablist" aria-label="Investigation surface" className="-mb-px flex gap-1 overflow-x-auto [scrollbar-width:none]">
        {THEATER_VIEWS.map((candidate, index) => {
          const selected = view === candidate;
          const count = counts[candidate];
          return (
            <button
              key={candidate}
              ref={(node) => {
                refs.current[candidate] = node;
              }}
              type="button"
              role="tab"
              id={`theater-tab-${candidate}`}
              aria-selected={selected}
              aria-controls={`theater-tabpanel-${candidate}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => onChange(candidate)}
              onKeyDown={(event) => onKeyDown(event, index)}
              className={cn(
                "relative inline-flex h-11 shrink-0 items-center gap-2 border-b-2 px-3 text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring",
                selected ? "border-text-primary text-text-primary" : "border-transparent text-text-muted hover:border-rule-emphasized hover:text-text-secondary",
              )}
            >
              {THEATER_VIEW_LABELS[candidate]}
              {count !== undefined ? (
                <span className={cn("rounded-sm px-1 font-mono text-[0.6875rem] tabular-nums", selected ? "bg-surface-selected text-text-secondary" : "text-text-muted")}>
                  {count}
                </span>
              ) : null}
            </button>
          );
        })}
      </div>
    </div>
  );
}
