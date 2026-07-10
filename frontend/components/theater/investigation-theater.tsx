"use client";

import { CardTitle, MetaLabel, PageTitle } from "@/components/primitives/typography";
import { UnavailableState } from "@/components/status/unavailable-state";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useTimelinePlayback } from "@/lib/hooks/use-timeline-playback";
import type { IncidentPresentationProjection, LifecycleStatus } from "@/lib/investigation/projection-types";
import type { EventStreamConnectionState } from "@/lib/investigation/event-stream";
import { LifecycleBadge } from "./lifecycle-badge";
import { PlaybackControls } from "./playback-controls";
import { TimelinePanel } from "./timeline-panel";
import { NodeGraphPanel } from "./node-graph-panel";
import { EvidencePanel } from "./evidence-panel";
import { ReasoningPanel } from "./reasoning-panel";
import { ApprovalPanel, type ApprovalMutationHandlers } from "./approval-panel";
import { CompletionPanel } from "./completion-panel";

const CONNECTION_STATE_LABELS: Record<EventStreamConnectionState, string> = {
  unavailable: "Live updates unavailable",
  connecting: "Connecting…",
  open: "Live",
  closed: "Stream closed",
  error: "Reconnecting…",
};

export interface InvestigationTheaterProps {
  projection: IncidentPresentationProjection;
  headerLifecycleStatus: LifecycleStatus;
  connectionState?: EventStreamConnectionState;
  approvalMutation?: ApprovalMutationHandlers;
}

export function InvestigationTheater({ projection, headerLifecycleStatus, connectionState, approvalMutation }: InvestigationTheaterProps) {
  const { isEngineering } = usePresentationMode();
  useTimelinePlayback(projection.timeline.length);

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <MetaLabel>{projection.source === "live" ? "Live investigation" : "Showcase replay"}</MetaLabel>
          <LifecycleBadge status={headerLifecycleStatus} />
          {projection.source === "live" && connectionState ? (
            <span className="font-mono text-xs text-text-muted">{CONNECTION_STATE_LABELS[connectionState]}</span>
          ) : null}
        </div>
        <PageTitle>{projection.title}</PageTitle>
        {projection.subtitle.available ? <p className="text-text-secondary">{projection.subtitle.value}</p> : null}
        {projection.narrativeSummary.available ? <p className="max-w-3xl text-text-secondary">{projection.narrativeSummary.value}</p> : null}
      </header>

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
  );
}
