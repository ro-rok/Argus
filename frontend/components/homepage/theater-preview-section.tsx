"use client";

import { useState } from "react";
import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { projectFromReplayTranscript } from "@/lib/investigation/showcase-reducer";
import { EvidenceCard } from "@/components/evidence/evidence-card";
import { StatusBadge } from "@/components/status/status-badge";
import { Body, Caption } from "@/components/primitives/typography";
import { LoadingState, ErrorState, EmptyState } from "@/components/primitives/states";
import { FadeInNewData } from "@/components/motion/primitives";
import { cn } from "@/lib/utils";

const INCIDENT_ID = "REAL-INC-003";

const PREVIEW_STAGES = [
  { phase: "alert_received", label: "Alert" },
  { phase: "context_retrieved", label: "Retrieve Context" },
  { phase: "tool_result", label: "Gather Evidence" },
  { phase: "causal_hypothesis_v2", label: "Hypothesis" },
  { phase: "causal_hypothesis_v3", label: "Validation" },
] as const;

/** A restrained preview of the real Investigation Theater -- not the full
 * `InvestigationTheater`. Every stage's content is a real, already-projected
 * REAL-INC-003 timeline entry/evidence item; selecting a stage never
 * fabricates data the artifact doesn't contain. */
export function TheaterPreviewSection() {
  const { replayQuery, evidenceQuery } = useShowcaseIncident(INCIDENT_ID);
  const [activePhase, setActivePhase] = useState<(typeof PREVIEW_STAGES)[number]["phase"]>(
    PREVIEW_STAGES[1].phase,
  );

  if (replayQuery.isLoading) {
    return <LoadingState label="Loading investigation preview" />;
  }
  if (replayQuery.isError || !replayQuery.data) {
    return <ErrorState description={`${INCIDENT_ID}'s showcase replay could not be loaded right now.`} />;
  }

  const projection = projectFromReplayTranscript(replayQuery.data, {
    evidenceAppendix: evidenceQuery.data,
  });
  const entriesForPhase = projection.timeline.filter((entry) => entry.phaseOrEventType === activePhase);
  const evidenceIds = new Set(entriesForPhase.flatMap((entry) => entry.evidenceIds));
  const evidenceForPhase = projection.evidence.filter((item) => evidenceIds.has(item.evidenceId));

  return (
    <div className="grid gap-8 lg:grid-cols-[240px_1fr]">
      <ol className="flex gap-1 overflow-x-auto lg:flex-col" aria-label="REAL-INC-003 investigation stages">
        {PREVIEW_STAGES.map(({ phase, label }) => (
          <li key={phase}>
            <button
              type="button"
              onClick={() => setActivePhase(phase)}
              aria-pressed={activePhase === phase}
              className={cn(
                "w-full whitespace-nowrap rounded-md px-3 py-2 text-left text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
                activePhase === phase
                  ? "bg-surface-selected text-text-primary"
                  : "text-text-secondary hover:bg-surface-hover hover:text-text-primary",
              )}
            >
              {label}
            </button>
          </li>
        ))}
      </ol>

      <FadeInNewData motionKey={activePhase} className="flex flex-col gap-4">
        {entriesForPhase.length === 0 ? (
          <EmptyState
            title="No real events at this stage"
            description="This stage produced no bundled timeline entries for this incident."
          />
        ) : (
          entriesForPhase.map((entry) => (
            <div key={entry.id} className="flex flex-col gap-2 rounded-lg border border-border-subtle bg-surface p-4">
              <div className="flex items-center justify-between gap-3">
                <Body as="span" className="text-sm font-medium text-text-primary">
                  {entry.title}
                </Body>
                <StatusBadge status={entry.status} />
              </div>
              <Caption>{entry.summary}</Caption>
            </div>
          ))
        )}

        {evidenceForPhase.length > 0 ? (
          <div className="grid gap-3 sm:grid-cols-2">
            {evidenceForPhase.map((item) =>
              item.kind === "tool_observation" ? (
                <EvidenceCard
                  key={item.evidenceId}
                  kind="tool_observation"
                  evidenceId={item.evidenceId}
                  toolName={item.sourceName}
                  subject={item.summary ?? ""}
                  status={item.status}
                />
              ) : (
                <EvidenceCard
                  key={item.evidenceId}
                  kind="retrieved_context"
                  evidenceId={item.evidenceId}
                  title={item.summary ?? item.sourceName}
                  description={item.detail}
                  status={item.status}
                />
              ),
            )}
          </div>
        ) : null}
      </FadeInNewData>
    </div>
  );
}
