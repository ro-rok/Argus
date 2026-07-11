"use client";

import Link from "next/link";
import { CardTitle, Display, MetaLabel, Body, Caption } from "@/components/primitives/typography";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { UnavailableState } from "@/components/status/unavailable-state";
import { StatusBadge } from "@/components/status/status-badge";
import { EngineeringTakeaway } from "@/components/lab/engineering-takeaway";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useEngineeringEvolutionCorpus } from "@/lib/hooks/use-incident-corpus";
import type { EngineeringEvolutionStep } from "@/lib/incidents/corpus";

/** M10.7: "Engineering Evolution", REAL-INC-001 to 002 to 003, the
 * repeated investigation of the same real hard-dependency-outage fault
 * family. Structured as limitation exposed -> correction introduced -> what
 * became possible afterward, never a generic maturity score. Every field
 * comes from `EngineeringEvolutionStep`, itself built only from the
 * accepted `real_inc_001_002_003_evolution.json` comparison and each
 * incident's own summary. */

function Step({ step, isEngineering, isLast }: { step: EngineeringEvolutionStep; isEngineering: boolean; isLast: boolean }) {
  return (
    <div className="flex gap-4">
      <div className="flex flex-col items-center">
        <div className="flex size-8 shrink-0 items-center justify-center rounded-full border border-border-strong font-mono text-xs text-text-primary">{step.incidentId.slice(-2)}</div>
        {!isLast ? <div className="w-px flex-1 bg-border-subtle" /> : null}
      </div>
      <div className="flex flex-col gap-3 pb-10">
        <div className="flex flex-wrap items-center gap-2">
          <CardTitle as="h3" className="text-base">
            {step.title}
          </CardTitle>
          <StatusBadge status={step.overallPass ? "supported" : "insufficient"} label={step.overallPass ? "Full V3 pass" : "Partial pass"} />
        </div>
        <Body className="text-sm">{step.subtitle}</Body>

        <div className="flex flex-col gap-2 rounded-lg border border-border-subtle bg-surface p-4">
          <div className="flex flex-col gap-1">
            <MetaLabel className="text-[0.65rem] text-text-muted">Limitation exposed</MetaLabel>
            <Body className="text-sm">{step.limitationExposed}</Body>
          </div>
          <div className="flex flex-col gap-1">
            <MetaLabel className="text-[0.65rem] text-text-muted">Engineering correction</MetaLabel>
            <Body className="text-sm">
              {step.correctionIntroduced} {step.milestoneTag.available ? `(${step.milestoneTag.value.toUpperCase()})` : ""}
            </Body>
          </div>
          <div className="flex flex-col gap-1">
            <MetaLabel className="text-[0.65rem] text-text-muted">What became possible afterward</MetaLabel>
            <Body className="text-sm">{step.laterBehavior}</Body>
          </div>
        </div>

        {isEngineering ? (
          <Caption className="font-mono">
            {step.causalContractVersion} · {step.toolQueryContractStatus} · root cause correct: {String(step.rootCauseComponentCorrect)} · mechanism correct: {String(step.failureMechanismCorrect)}
          </Caption>
        ) : null}

        <Link
          href={step.theaterHref}
          className="inline-flex w-fit font-mono text-xs uppercase tracking-wide text-text-secondary transition-colors hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
        >
          Open {step.incidentId} investigation
        </Link>
      </div>
    </div>
  );
}

export function EngineeringEvolutionView() {
  const { isLoading, isError, data } = useEngineeringEvolutionCorpus();
  const { isEngineering } = usePresentationMode();

  if (isLoading) return <LoadingState label="Loading the engineering evolution sequence…" />;
  if (isError) return <ErrorState description="Could not load the engineering evolution comparison." />;
  if (!data.available) return <UnavailableState reason={data.reason} />;

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-3">
        <Display as="h2" className="text-2xl sm:text-3xl">
          The same fault family, investigated three times.
        </Display>
        <Body className="text-sm">
          REAL-INC-001, REAL-INC-002, and REAL-INC-003 all replay the same real hard dependency outage (chaos-001, a genuine SIGKILL of payment-service). Each run exposed a specific limitation, each
          limitation drove a specific engineering correction, and the next run shows exactly what that correction changed, no more and no less.
        </Body>
      </div>

      <div className="flex flex-col">
        {data.value.map((step, index) => (
          <Step key={step.incidentId} step={step} isEngineering={isEngineering} isLast={index === data.value.length - 1} />
        ))}
      </div>

      <EngineeringTakeaway>
        REAL-INC-003 is not universally better than REAL-INC-001, it is the same fault family with two specific defects fixed (a schema ambiguity, then a tool query contract gap). A residual
        lexical vocabulary gap remained open even after the full V3 pass, documented rather than hidden.
      </EngineeringTakeaway>
    </div>
  );
}
