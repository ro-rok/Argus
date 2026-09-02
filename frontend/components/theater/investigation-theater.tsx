"use client";

import { CardTitle, MetaLabel, PageTitle } from "@/components/primitives/typography";
import { UnavailableState } from "@/components/status/unavailable-state";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useTimelinePlayback } from "@/lib/hooks/use-timeline-playback";
import type { IncidentPresentationProjection, Maybe } from "@/lib/investigation/projection-types";
import type { EventStreamConnectionState } from "@/lib/investigation/event-stream";
import type { EvidenceGraphProjection } from "@/lib/investigation/evidence-graph-types";
import { useInvestigationTheaterStore, type TheaterView } from "@/stores/investigation-theater";
import { cn } from "@/lib/utils";
import { LifecycleBadge } from "./lifecycle-badge";
import { PlaybackControls } from "./playback-controls";
import { TimelinePanel } from "./timeline-panel";
import { NodeGraphPanel } from "./node-graph-panel";
import { EvidencePanel } from "./evidence-panel";
import { ReasoningPanel } from "./reasoning-panel";
import { ApprovalPanel, type ApprovalMutationHandlers } from "./approval-panel";
import { CompletionPanel } from "./completion-panel";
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

export function InvestigationTheater({ projection, isHistorical = false, connectionState, approvalMutation, evidenceGraph }: InvestigationTheaterProps) {
  const { isEngineering } = usePresentationMode();
  const view = useInvestigationTheaterStore((state) => state.view);
  const setView = useInvestigationTheaterStore((state) => state.setView);
  useTimelinePlayback(projection.timeline.length);

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <MetaLabel>{projection.source === "live" ? "Live investigation" : "Showcase replay"}</MetaLabel>
          <MetaLabel>{isHistorical ? "Historical investigation state" : "Investigation state"}</MetaLabel>
          <LifecycleBadge status={projection.lifecycleStatus} />
          {projection.source === "live" && connectionState ? (
            <span role="status" className="font-mono text-xs text-text-muted">
              Connection: {CONNECTION_STATE_LABELS[connectionState]}
            </span>
          ) : null}
        </div>
        <PageTitle>{projection.title}</PageTitle>
        {projection.subtitle.available ? <p className="text-text-secondary">{projection.subtitle.value}</p> : null}
        {projection.narrativeSummary.available ? <p className="max-w-3xl text-text-secondary">{projection.narrativeSummary.value}</p> : null}
      </header>

      <div role="tablist" aria-label="Investigation surface" className="flex w-fit gap-1 rounded-lg border border-border-subtle bg-bg-elevated p-1">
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
              view === candidate ? "bg-surface text-text-primary shadow-sm" : "text-text-muted hover:text-text-secondary",
            )}
          >
            {THEATER_VIEW_LABELS[candidate]}
          </button>
        ))}
      </div>

      <div id="theater-tabpanel-investigation" role="tabpanel" aria-labelledby="theater-tab-investigation" hidden={view !== "investigation"}>
        {view === "investigation" ? (
          <div className="flex flex-col gap-8">
            <section className="flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <CardTitle>Timeline</CardTitle>
                {projection.currentNodeName ? (
                  <span className="font-mono text-xs text-text-muted">current: {projection.currentNodeName.replace(/_/g, " ")}</span>
                ) : null}
              </div>
              <PlaybackControls timelineLength={projection.timeline.length} />
              <TimelinePanel entries={projection.timeline} className="max-h-[480px] overflow-y-auto rounded-lg border border-border-subtle p-2" />
            </section>

            <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
              <NodeGraphPanel nodes={projection.nodes} currentNodeName={projection.currentNodeName} />
              <ReasoningPanel hypothesis={projection.hypothesis} confidence={projection.confidence} />
            </div>

            <EvidencePanel evidence={projection.evidence} />

            <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
              <ApprovalPanel
                approval={projection.approval}
                approvalMutationSupported={projection.capabilities.approvalMutationSupported}
                mutation={approvalMutation}
              />
              <CompletionPanel finalState={projection.finalState} recovery={projection.recovery} />
            </div>

            {isEngineering && !projection.capabilities.engineeringDetailAvailable ? (
              <UnavailableState reason="Engineering detail is not available for this investigation source." />
            ) : null}
          </div>
        ) : null}
      </div>

      <div id="theater-tabpanel-evidence_graph" role="tabpanel" aria-labelledby="theater-tab-evidence_graph" hidden={view !== "evidence_graph"}>
        {view === "evidence_graph" ? <EvidenceGraphView graph={evidenceGraph} projection={projection} /> : null}
      </div>
    </div>
  );
}
