"use client";

import { useState } from "react";
import Link from "next/link";
import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { useRealInc005Falsification } from "@/lib/hooks/use-showcase-comparisons";
import { buildGroundingCaseStudy } from "@/lib/homepage/grounding-case-study";
import { STRUCTURAL_GROUNDING_STATUS_LABELS } from "@/lib/investigation/structural-grounding";
import { StatusBadge } from "@/components/status/status-badge";
import { MetaLabel, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { Button } from "@/components/ui/button";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { ResolveStatusBadge } from "@/components/motion/primitives";
import { cn } from "@/lib/utils";

const INCIDENT_ID = "REAL-INC-005";

type Step = "claim" | "citation" | "structural" | "semantic";
const STEP_ORDER: Step[] = ["claim", "citation", "structural", "semantic"];
const STEP_ACTION_LABEL: Record<Exclude<Step, "semantic">, string> = {
  claim: "Show cited evidence",
  citation: "Run structural check (V2)",
  structural: "Run semantic check (V3)",
};

/**
 * Chapter 05 -- the homepage's signature moment, and the Phase 3 lesson
 * stated at homepage scale: a valid citation is not proof.
 *
 * Composed as a four-row ledger the reader advances themselves. Each click
 * is an explicit, user-paced state change, never a forced or looping
 * animation, and every value comes from `buildGroundingCaseStudy`, which
 * only reads the accepted REAL-INC-005 artifacts.
 *
 * The two verdicts are deliberately stacked and adjacent: the structural
 * pass sits directly above the semantic verdict that contradicts the
 * comfortable reading of it. V2 and V3 answer different questions, and the
 * layout is what makes that legible before the labels do.
 */
export function GroundingCaseStudySection() {
  const { replayQuery, evidenceQuery } = useShowcaseIncident(INCIDENT_ID);
  const falsificationQuery = useRealInc005Falsification();
  const [stepIndex, setStepIndex] = useState(0);

  if (replayQuery.isLoading || evidenceQuery.isLoading || falsificationQuery.isLoading) {
    return <LoadingState label="Loading grounding case study" />;
  }
  if (!replayQuery.data || !evidenceQuery.data || !falsificationQuery.data) {
    return <ErrorState description={`${INCIDENT_ID}'s grounding artifacts could not be loaded right now.`} />;
  }

  const caseStudyResult = buildGroundingCaseStudy(replayQuery.data, evidenceQuery.data, falsificationQuery.data);
  if (!caseStudyResult.available) {
    return <ErrorState description={caseStudyResult.reason} />;
  }
  const study = caseStudyResult.value;
  const step = STEP_ORDER[stepIndex];
  const reached = (target: Step) => STEP_ORDER.indexOf(target) <= stepIndex;

  return (
    <div className="flex flex-col gap-8">
      <ol className="border-t border-rule-emphasized">
        <LedgerRow index="01" label="Claim" state="reached">
          <p className="text-base leading-relaxed text-text-primary">{study.claimValue}</p>
          <Caption className="mt-2">{INCIDENT_ID} · causal hypothesis (failure_mechanism)</Caption>
        </LedgerRow>

        <LedgerRow index="02" label="Cited evidence" state={reached("citation") ? "reached" : "pending"}>
          {reached("citation") ? (
            <>
              <IdentifierLabel className="block break-all text-text-secondary">
                {study.citationToolName}({JSON.stringify(study.citationArgs)})
              </IdentifierLabel>
              <p className="mt-2 font-mono text-sm text-semantic-observation">
                {study.citationMatchCount === 0
                  ? "0 matches"
                  : `${study.citationMatchCount ?? "unknown"} matches`}
              </p>
              <Caption className="mt-2">
                A real tool call, really recorded, really cited by the claim above.
              </Caption>
            </>
          ) : (
            <PendingLine />
          )}
        </LedgerRow>

        <LedgerRow index="03" label="Structural grounding (V2)" state={reached("structural") ? "reached" : "pending"}>
          {reached("structural") ? (
            <>
              <ResolveStatusBadge motionKey="v2">
                <StatusBadge
                  status={study.structuralGroundingStatusValue}
                  label={STRUCTURAL_GROUNDING_STATUS_LABELS[study.structuralGroundingStatusValue]}
                />
              </ResolveStatusBadge>
              <IdentifierLabel className="mt-3 block break-words">{study.structuralGroundingStatusRaw}</IdentifierLabel>
              <Caption className="mt-2">
                V2 asks whether the claim cites a structurally valid evidence ID. It does. That is the whole
                question V2 asks.
              </Caption>
            </>
          ) : (
            <PendingLine />
          )}
        </LedgerRow>

        <LedgerRow index="04" label="Semantic grounding (V3)" state={reached("semantic") ? "verdict" : "pending"}>
          {reached("semantic") ? (
            <>
              <ResolveStatusBadge motionKey="v3">
                <StatusBadge status={study.semanticSupportStatus} />
              </ResolveStatusBadge>
              {study.semanticJudgeReason ? (
                <p className="mt-3 max-w-[62ch] text-sm leading-relaxed text-text-secondary">
                  {study.semanticJudgeReason}
                </p>
              ) : null}
              <IdentifierLabel className="mt-2 block break-words">{study.validatorProvenance}</IdentifierLabel>
              <Caption className="mt-3">
                V3 asks a different question: does the cited evidence actually support what the claim says?
                Here it does not. The citation was never the proof.
              </Caption>
            </>
          ) : (
            <PendingLine />
          )}
        </LedgerRow>
      </ol>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        {step !== "semantic" ? (
          <Button size="sm" onClick={() => setStepIndex((current) => Math.min(current + 1, STEP_ORDER.length - 1))}>
            {STEP_ACTION_LABEL[step]}
          </Button>
        ) : (
          <Button size="sm" variant="outline" onClick={() => setStepIndex(0)}>
            Reset
          </Button>
        )}
        <Button
          size="sm"
          variant="ghost"
          nativeButton={false}
          render={<Link href={`/incidents/${INCIDENT_ID}?view=evidence-graph&claim=failure_mechanism`} />}
        >
          Open this claim in the Evidence Graph
        </Button>
        <Button size="sm" variant="ghost" nativeButton={false} render={<Link href="/lab?tab=grounding" />}>
          Explore Semantic Grounding
        </Button>
      </div>
    </div>
  );
}

/** One ledger row. `pending` rows keep their label and their place in the
 * sequence, so the reader always sees how many steps remain rather than
 * having content appear out of nowhere. */
function LedgerRow({
  index,
  label,
  state,
  children,
}: {
  index: string;
  label: string;
  state: "reached" | "pending" | "verdict";
  children: React.ReactNode;
}) {
  return (
    <li
      className={cn(
        "grid gap-3 border-b py-6 sm:grid-cols-[minmax(0,11rem)_minmax(0,1fr)] sm:gap-6",
        state === "verdict" ? "border-semantic-failed/40" : "border-rule-quiet",
      )}
    >
      <div className="flex items-baseline gap-3">
        <span className="font-mono text-annotation tabular-nums text-text-muted">{index}</span>
        <MetaLabel
          as="span"
          className={cn(state === "pending" ? "text-text-muted" : "text-text-secondary")}
        >
          {label}
        </MetaLabel>
      </div>
      <div className="min-w-0">{children}</div>
    </li>
  );
}

function PendingLine() {
  return (
    <p className="font-mono text-annotation text-text-muted">
      <span aria-hidden="true" className="mr-2 inline-block h-px w-6 translate-y-[-3px] bg-rule-emphasized" />
      not run yet
    </p>
  );
}
