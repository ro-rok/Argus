"use client";

import { useState } from "react";
import Link from "next/link";
import { ChevronRight } from "lucide-react";
import { MetaLabel, Body, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { StatMeasure } from "@/components/primitives/stat-measure";
import { FadeInNewData } from "@/components/motion/primitives";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { cn } from "@/lib/utils";
import { ENGINEERING_JOURNEY, type JourneyStage } from "@/lib/engineering/journey";

/**
 * M10.6 Phase B / Phase 5: the ARGUS engineering record. All ten milestones
 * live on one always-visible vertical spine; each is a disclosure that
 * expands in place into its full problem -> failure observed -> decision ->
 * correction -> measurable-outcome record. Not a tab switcher and not a
 * marketing timeline: every entry ends in something that became measurable
 * afterward, before/after values are shown honestly (a low baseline or a
 * miss is never dressed in a "supported" colour), and Engineering mode adds
 * the evidence file paths. Related accepted incidents are linked only where
 * the milestone's own record already names them.
 */

const ACCEPTED_INCIDENT_IDS = ["REAL-INC-001", "REAL-INC-002", "REAL-INC-003", "REAL-INC-004", "REAL-INC-005"] as const;

/** Accepted incident ids the milestone's own text or evidence already
 * references, derived rather than invented. */
function relatedIncidentIds(stage: JourneyStage): string[] {
  const haystack = [stage.problem, stage.failureObserved, stage.decision, stage.correction, ...stage.evidence.map((e) => `${e.label} ${e.path}`)]
    .join(" ")
    .toUpperCase();
  return ACCEPTED_INCIDENT_IDS.filter((id) => haystack.includes(id));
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
    <div className="grid grid-cols-1 gap-x-8 gap-y-5 sm:grid-cols-2">
      {outcome.map((metric) => (
        <StatMeasure key={metric.label} size="sm" label={metric.label} value={metric.value} previousValue={metric.previousValue} />
      ))}
    </div>
  );
}

function StageEntry({
  stage,
  index,
  isOpen,
  isLast,
  onToggle,
}: {
  stage: JourneyStage;
  index: number;
  isOpen: boolean;
  isLast: boolean;
  onToggle: () => void;
}) {
  const { isEngineering } = usePresentationMode();
  const panelId = `journey-panel-${stage.id}`;
  const related = relatedIncidentIds(stage);

  return (
    <li className="relative flex gap-4">
      <div className="flex flex-col items-center">
        <span
          className={cn(
            "mt-3 flex size-7 shrink-0 items-center justify-center rounded-full border font-mono text-[0.65rem] tabular-nums",
            isOpen ? "border-rule-emphasized bg-bg-base text-text-primary" : "border-rule-standard bg-bg-base text-text-muted",
          )}
        >
          {String(index + 1).padStart(2, "0")}
        </span>
        {!isLast ? <span className="w-px flex-1 bg-rule-standard" /> : null}
      </div>

      <div className="flex min-w-0 flex-1 flex-col pb-8">
        <button
          type="button"
          aria-pressed={isOpen}
          aria-expanded={isOpen}
          aria-controls={panelId}
          onClick={onToggle}
          className="group flex items-start gap-3 py-2.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
        >
          <ChevronRight
            className={cn("mt-1 size-3.5 shrink-0 text-text-muted transition-transform", isOpen ? "rotate-90" : "")}
            aria-hidden="true"
          />
          <span className="flex flex-col gap-1">
            <MetaLabel className="text-[0.65rem] text-text-muted">{stage.milestoneLabel}</MetaLabel>
            <span className={cn("text-base font-medium sm:text-lg", isOpen ? "text-text-primary" : "text-text-secondary group-hover:text-text-primary")}>
              {stage.title}
            </span>
            {!isOpen ? <Caption className="line-clamp-2 max-w-2xl text-xs">{stage.problem}</Caption> : null}
          </span>
        </button>

        {isOpen ? (
          <FadeInNewData id={panelId} motionKey={stage.id} className="mt-2 flex max-w-3xl flex-col gap-6 border-l-2 border-rule-standard pl-4">
            <div className="flex flex-col gap-5">
              <StageBlock label="Problem">{stage.problem}</StageBlock>
              <StageBlock label="Failure observed">{stage.failureObserved}</StageBlock>
              <StageBlock label="Decision">{stage.decision}</StageBlock>
              <StageBlock label="Correction">{stage.correction}</StageBlock>
            </div>

            <div className="flex flex-col gap-3 border-t border-rule-standard pt-5">
              <MetaLabel className="text-[0.65rem] text-text-muted">What became measurable afterward</MetaLabel>
              <OutcomeMetrics outcome={stage.outcome} />
            </div>

            {related.length > 0 ? (
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-rule-standard pt-4">
                <MetaLabel className="text-[0.65rem] text-text-muted">Related accepted incidents</MetaLabel>
                {related.map((id) => (
                  <Link
                    key={id}
                    href={`/incidents/${id}`}
                    className="font-mono text-xs text-text-secondary underline underline-offset-4 transition-colors hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
                  >
                    {id}
                  </Link>
                ))}
              </div>
            ) : null}

            {isEngineering ? (
              <div className="flex flex-col gap-1.5 border-t border-rule-standard pt-4">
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
        ) : null}
      </div>
    </li>
  );
}

export function JourneyExplorer() {
  const [openId, setOpenId] = useState<string>(ENGINEERING_JOURNEY[0].id);

  return (
    <div className="flex flex-col gap-8">
      <Body className="max-w-2xl text-sm">
        Ten milestones, each starting from a real problem and ending in something that became measurable afterward. Open any
        milestone to read its full record; every entry maps to components you can inspect in the{" "}
        <Link href="/architecture" className="text-text-primary underline underline-offset-4 hover:text-text-secondary">
          system map
        </Link>
        .
      </Body>

      <ol className="flex flex-col">
        {ENGINEERING_JOURNEY.map((stage, index) => (
          <StageEntry
            key={stage.id}
            stage={stage}
            index={index}
            isOpen={openId === stage.id}
            isLast={index === ENGINEERING_JOURNEY.length - 1}
            onToggle={() => setOpenId((current) => (current === stage.id ? "" : stage.id))}
          />
        ))}
      </ol>
    </div>
  );
}
