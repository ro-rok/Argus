"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { CardTitle, Display, MetaLabel, Body, Caption } from "@/components/primitives/typography";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { UnavailableState } from "@/components/status/unavailable-state";
import { StatusBadge } from "@/components/status/status-badge";
import { EngineeringTakeaway } from "@/components/lab/engineering-takeaway";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useHasMounted } from "@/lib/hooks/use-has-mounted";
import { useEngineeringEvolutionCorpus } from "@/lib/hooks/use-incident-corpus";
import type { EngineeringEvolutionStep } from "@/lib/incidents/corpus";
import { ContaminationNotice } from "./contamination-notice";

/** M10.7 / Phase 5: "Engineering Evolution", REAL-INC-001 to 002 to 003, the
 * repeated investigation of the same real hard-dependency-outage fault
 * family. Structured as limitation exposed -> correction introduced -> what
 * became possible afterward, on a numbered spine, never a generic maturity
 * score. Every field comes from `EngineeringEvolutionStep`, itself built
 * only from the accepted `real_inc_001_002_003_evolution.json` comparison
 * and each incident's own summary. */

function EvolutionField({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <MetaLabel className="text-xs text-text-muted">{label}</MetaLabel>
      <Body className="text-sm">{children}</Body>
    </div>
  );
}

function Step({ step, isEngineering, isLast }: { step: EngineeringEvolutionStep; isEngineering: boolean; isLast: boolean }) {
  return (
    <li className="flex gap-4">
      <div className="flex flex-col items-center">
        <div className="flex size-8 shrink-0 items-center justify-center rounded-full border border-rule-emphasized font-mono text-xs text-text-primary">
          {step.incidentId.slice(-2)}
        </div>
        {!isLast ? <div className="w-px flex-1 bg-rule-standard" /> : null}
      </div>
      <div className="flex flex-col gap-3 pb-10">
        <div className="flex flex-wrap items-center gap-2">
          <CardTitle as="h3" className="text-base">
            {step.title}
          </CardTitle>
          <StatusBadge status={step.overallPass ? "supported" : "insufficient"} label={step.overallPass ? "Full V3 pass" : "Partial pass"} />
        </div>
        <Body className="max-w-3xl text-sm">{step.subtitle}</Body>

        <div className="flex max-w-3xl flex-col gap-3 border-l-2 border-rule-standard pl-4">
          <EvolutionField label="Limitation exposed">{step.limitationExposed}</EvolutionField>
          <EvolutionField label="Engineering correction">
            {step.correctionIntroduced} {step.milestoneTag.available ? `(${step.milestoneTag.value.toUpperCase()})` : ""}
          </EvolutionField>
          <EvolutionField label="What became possible afterward">{step.laterBehavior}</EvolutionField>
        </div>

        {isEngineering ? (
          <Caption className="font-mono">
            {step.causalContractVersion} &middot; {step.toolQueryContractStatus} &middot; root cause correct: {String(step.rootCauseComponentCorrect)} &middot; mechanism correct: {String(step.failureMechanismCorrect)}
          </Caption>
        ) : null}

        <Link
          href={step.theaterHref}
          className="inline-flex w-fit text-xs first-letter:uppercase text-text-secondary transition-colors hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
        >
          Open {step.incidentId} investigation
        </Link>
      </div>
    </li>
  );
}

export function EngineeringEvolutionView() {
  const hasMounted = useHasMounted();
  const { isLoading, isError, data } = useEngineeringEvolutionCorpus();
  const { isEngineering } = usePresentationMode();

  if (!hasMounted || isLoading) return <LoadingState label="Loading the engineering evolution sequence…" />;
  if (isError) return <ErrorState description="Could not load the engineering evolution comparison." />;
  if (!data.available) return <UnavailableState reason={data.reason} />;

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-3">
        <Display as="h2" className="text-2xl sm:text-3xl">
          The same fault family, investigated three times.
        </Display>
        <Body className="max-w-2xl text-sm">
          REAL-INC-001, REAL-INC-002, and REAL-INC-003 all replay the same real hard dependency outage (chaos-001, a genuine SIGKILL of payment-service). Each run exposed a specific limitation, each
          limitation drove a specific engineering correction, and the next run shows exactly what that correction changed, no more and no less.
        </Body>
      </div>

      <div className="flex max-w-2xl flex-col gap-2">
        <ContaminationNotice incidentId="REAL-INC-002" />
        <ContaminationNotice incidentId="REAL-INC-003" />
      </div>

      <ol className="flex flex-col">
        {data.value.map((step, index) => (
          <Step key={step.incidentId} step={step} isEngineering={isEngineering} isLast={index === data.value.length - 1} />
        ))}
      </ol>

      <EngineeringTakeaway>
        REAL-INC-003 is not universally better than REAL-INC-001, it is the same fault family with two specific defects fixed (a schema ambiguity, then a tool query contract gap). A residual
        lexical vocabulary gap remained open even after the full V3 pass, documented rather than hidden.
      </EngineeringTakeaway>
    </div>
  );
}
