"use client";

import { useState } from "react";
import { CardTitle, MetaLabel, Body, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { FadeInNewData } from "@/components/motion/primitives";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { cn } from "@/lib/utils";
import { ENGINEERING_JOURNEY, type JourneyStage } from "@/lib/engineering/journey";

/**
 * M10.6 Phase B: the real engineering journey: problem, failure observed,
 * decision, correction, evidence, one milestone at a time. Not a decorative
 * timeline: every stage ends with a measurable outcome, and Story/Engineering
 * mode read the exact same `JourneyStage` record (Engineering mode adds the
 * evidence file paths, nothing more).
 */

function StageRail({ selectedId, onSelect }: { selectedId: string; onSelect: (id: string) => void }) {
  return (
    <ol className="flex gap-2 overflow-x-auto pb-2 lg:flex-col lg:overflow-visible lg:pb-0">
      {ENGINEERING_JOURNEY.map((stage) => {
        const isActive = stage.id === selectedId;
        return (
          <li key={stage.id} className="shrink-0 lg:shrink">
            <button
              type="button"
              aria-pressed={isActive}
              onClick={() => onSelect(stage.id)}
              className={cn(
                "flex w-full flex-col gap-0.5 rounded-lg border px-3 py-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring lg:px-3 lg:py-2.5",
                isActive
                  ? "border-semantic-observation/50 bg-semantic-observation/10"
                  : "border-border-subtle bg-surface hover:border-border-default",
              )}
            >
              <span className="font-mono text-[0.65rem] uppercase tracking-wide text-text-muted">{stage.milestoneLabel}</span>
              <span className={cn("whitespace-nowrap text-sm font-medium lg:whitespace-normal", isActive ? "text-text-primary" : "text-text-secondary")}>
                {stage.title}
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}

function StageBlock({ label, children }: { label: string; children: string }) {
  return (
    <div className="flex flex-col gap-1.5">
      <MetaLabel className="text-[0.65rem] text-text-muted">{label}</MetaLabel>
      <Body className="text-sm">{children}</Body>
    </div>
  );
}

function OutcomeMetrics({ outcome }: { outcome: JourneyStage["outcome"] }) {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
      {outcome.map((metric) => (
        <div key={metric.label} className="flex flex-col gap-1 rounded-lg border border-border-subtle bg-bg-elevated p-3">
          <MetaLabel className="text-[0.65rem]">{metric.label}</MetaLabel>
          <div className="flex items-baseline gap-2">
            <span className="font-mono text-lg text-semantic-supported">{metric.value}</span>
            {metric.previousValue ? <span className="font-mono text-xs text-text-muted line-through">{metric.previousValue}</span> : null}
          </div>
        </div>
      ))}
    </div>
  );
}

function StageDetail({ stage }: { stage: JourneyStage }) {
  const { isEngineering } = usePresentationMode();

  return (
    <FadeInNewData motionKey={stage.id} className="flex flex-col gap-6 rounded-lg border border-border-subtle bg-surface p-5 sm:p-6">
      <div className="flex flex-col gap-1">
        <MetaLabel className="text-[0.65rem] text-text-muted">{stage.milestoneLabel}</MetaLabel>
        <CardTitle className="text-xl sm:text-2xl">{stage.title}</CardTitle>
      </div>

      <div className="flex flex-col gap-5 border-t border-border-subtle pt-5">
        <StageBlock label="Problem">{stage.problem}</StageBlock>
        <StageBlock label="Failure observed">{stage.failureObserved}</StageBlock>
        <StageBlock label="Decision">{stage.decision}</StageBlock>
        <StageBlock label="Correction">{stage.correction}</StageBlock>
      </div>

      <div className="flex flex-col gap-2 border-t border-border-subtle pt-5">
        <MetaLabel className="text-[0.65rem] text-text-muted">What became measurable afterward</MetaLabel>
        <OutcomeMetrics outcome={stage.outcome} />
      </div>

      {isEngineering ? (
        <div className="flex flex-col gap-1.5 border-t border-border-subtle pt-5">
          <MetaLabel className="text-[0.65rem] text-text-muted">Evidence</MetaLabel>
          <ul className="flex flex-col gap-1.5">
            {stage.evidence.map((ref) => (
              <li key={ref.path} className="flex flex-col gap-0.5">
                <Caption className="text-xs">{ref.label}</Caption>
                <IdentifierLabel className="break-all">{ref.path}</IdentifierLabel>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </FadeInNewData>
  );
}

export function JourneyExplorer() {
  const [selectedId, setSelectedId] = useState<string>(ENGINEERING_JOURNEY[0].id);
  const selectedStage = ENGINEERING_JOURNEY.find((s) => s.id === selectedId) ?? ENGINEERING_JOURNEY[0];

  return (
    <div className="grid grid-cols-1 gap-8 lg:grid-cols-[240px_minmax(0,1fr)] lg:items-start">
      <StageRail selectedId={selectedId} onSelect={setSelectedId} />
      <StageDetail stage={selectedStage} />
    </div>
  );
}
