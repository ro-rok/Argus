"use client";

import { useTimelinePlayback } from "@/lib/hooks/use-timeline-playback";
import type { IncidentPresentationProjection, Maybe } from "@/lib/investigation/projection-types";
import type { EventStreamConnectionState } from "@/lib/investigation/event-stream";
import type { EvidenceGraphProjection } from "@/lib/investigation/evidence-graph-types";
import { useInvestigationTheaterStore, type TheaterView } from "@/stores/investigation-theater";
import { cn } from "@/lib/utils";
import { IncidentSpine } from "./causal/incident-spine";
import { TheaterWorkspace } from "./causal/theater-workspace";
import { type ApprovalMutationHandlers } from "./approval-panel";
import { EvidenceGraphView } from "./evidence-graph/evidence-graph-view";

const THEATER_VIEW_LABELS: Record<TheaterView, string> = {
  investigation: "Investigation",
  evidence_graph: "Evidence Graph",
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
}

export function InvestigationTheater({
  projection,
  isHistorical = false,
  connectionState,
  approvalMutation,
  evidenceGraph,
}: InvestigationTheaterProps) {
  const view = useInvestigationTheaterStore((state) => state.view);
  const setView = useInvestigationTheaterStore((state) => state.setView);
  useTimelinePlayback(projection.timeline.length);

  const lastSeq = projection.timeline.length > 0 ? projection.timeline[projection.timeline.length - 1].sequence : null;
  const asOfLabel =
    lastSeq === null ? null : isHistorical ? `As of seq ${lastSeq}` : `Latest available · seq ${lastSeq}`;
  const connectionStateLabel =
    projection.source === "live" && connectionState ? CONNECTION_STATE_LABELS[connectionState] : null;

  return (
    <div className="flex flex-col gap-6">
      <IncidentSpine
        projection={projection}
        isHistorical={isHistorical}
        connectionStateLabel={connectionStateLabel}
        asOfLabel={asOfLabel}
      >
        <div
          role="tablist"
          aria-label="Investigation surface"
          className="flex w-fit gap-1 rounded-lg border border-rule-standard bg-surface-field p-1"
        >
          {(Object.keys(THEATER_VIEW_LABELS) as TheaterView[]).map((candidate) => (
            <button
              key={candidate}
              type="button"
              role="tab"
              id={`theater-tab-${candidate}`}
              aria-selected={view === candidate}
              aria-controls={`theater-tabpanel-${candidate}`}
              onClick={() => setView(candidate)}
              className={cn(
                "rounded-md px-3 py-1.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
                view === candidate ? "bg-surface-selected text-text-primary" : "text-text-muted hover:text-text-secondary",
              )}
            >
              {THEATER_VIEW_LABELS[candidate]}
            </button>
          ))}
        </div>
      </IncidentSpine>

      <div
        id="theater-tabpanel-investigation"
        role="tabpanel"
        aria-labelledby="theater-tab-investigation"
        hidden={view !== "investigation"}
      >
        {view === "investigation" ? (
          <TheaterWorkspace projection={projection} isHistorical={isHistorical} approvalMutation={approvalMutation} />
        ) : null}
      </div>

      <div
        id="theater-tabpanel-evidence_graph"
        role="tabpanel"
        aria-labelledby="theater-tab-evidence_graph"
        hidden={view !== "evidence_graph"}
      >
        {view === "evidence_graph" ? <EvidenceGraphView graph={evidenceGraph} projection={projection} /> : null}
      </div>
    </div>
  );
}
