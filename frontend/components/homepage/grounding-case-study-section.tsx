"use client";

import { useState } from "react";
import Link from "next/link";
import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { useRealInc005Falsification } from "@/lib/hooks/use-showcase-comparisons";
import { buildGroundingCaseStudy } from "@/lib/homepage/grounding-case-study";
import { StatusBadge } from "@/components/status/status-badge";
import { MetaLabel, Caption } from "@/components/primitives/typography";
import { Button } from "@/components/ui/button";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { ResolveStatusBadge } from "@/components/motion/primitives";

const INCIDENT_ID = "REAL-INC-005";

type Step = "claim" | "citation" | "structural" | "semantic";
const STEP_ORDER: Step[] = ["claim", "citation", "structural", "semantic"];
const STEP_ACTION_LABEL: Record<Exclude<Step, "semantic">, string> = {
  claim: "Show cited evidence",
  citation: "Run structural check (V2)",
  structural: "Run semantic check (V3)",
};

/** Display labels keyed by the canonical status VALUE (never by incident),
 * so the label always tracks whatever `structuralGroundingStatusValue`
 * actually resolves to -- if the underlying data ever changed to "failed",
 * this label changes with it instead of silently staying "grounded". */
const STRUCTURAL_STATUS_LABELS: Partial<Record<string, string>> = {
  supported: "Structurally grounded",
  failed: "Structurally invalid",
  unavailable: "Structural grounding not assessable",
};

/** "A valid citation is not proof" -- the REAL-INC-005 semantic-grounding
 * centerpiece. Each click is an explicit, user-paced state change (never a
 * forced/looping animation): claim -> citation -> V2 structural pass -> V3
 * semantic verdict. Every value rendered comes from `buildGroundingCaseStudy`,
 * which itself only reads real bundled artifacts. */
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

  return (
    <div className="flex flex-col gap-6">
      <div className="rounded-xl border border-border-subtle bg-bg-elevated p-6 sm:p-8">
        <div className="flex flex-col gap-4">
          <div>
            <MetaLabel>Claim</MetaLabel>
            <p className="mt-1 text-lg font-medium text-text-primary">{study.claimValue}</p>
            <Caption className="mt-1">{INCIDENT_ID} · causal hypothesis (failure_mechanism)</Caption>
          </div>

          {step !== "claim" ? (
            <div className="border-t border-border-subtle pt-4">
              <MetaLabel>Cited evidence</MetaLabel>
              <p className="mt-1 font-mono text-sm text-text-secondary">
                {study.citationToolName}({JSON.stringify(study.citationArgs)})
              </p>
              <p className="mt-1 text-sm text-semantic-observation">
                {study.citationMatchCount === 0 ? "0 matches" : `${study.citationMatchCount ?? "unknown"} matches`}
              </p>
            </div>
          ) : null}

          {step === "structural" || step === "semantic" ? (
            <div className="border-t border-border-subtle pt-4">
              <MetaLabel>Structural grounding (V2)</MetaLabel>
              <div className="mt-2">
                <ResolveStatusBadge motionKey="v2">
                  <StatusBadge
                    status={study.structuralGroundingStatusValue}
                    label={STRUCTURAL_STATUS_LABELS[study.structuralGroundingStatusValue]}
                  />
                </ResolveStatusBadge>
              </div>
              <Caption className="mt-1">{study.structuralGroundingStatusRaw}</Caption>
            </div>
          ) : null}

          {step === "semantic" ? (
            <div className="border-t border-border-subtle pt-4">
              <MetaLabel>Semantic grounding (V3)</MetaLabel>
              <div className="mt-2">
                <ResolveStatusBadge motionKey="v3">
                  <StatusBadge status={study.semanticSupportStatus} />
                </ResolveStatusBadge>
              </div>
              {study.semanticJudgeReason ? <Caption className="mt-1">{study.semanticJudgeReason}</Caption> : null}
              <Caption className="mt-1 italic">{study.validatorProvenance}</Caption>
            </div>
          ) : null}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-4">
        {step !== "semantic" ? (
          <Button size="sm" onClick={() => setStepIndex((current) => Math.min(current + 1, STEP_ORDER.length - 1))}>
            {STEP_ACTION_LABEL[step]}
          </Button>
        ) : (
          <Button size="sm" variant="outline" onClick={() => setStepIndex(0)}>
            Reset
          </Button>
        )}
        <Button size="sm" variant="ghost" nativeButton={false} render={<Link href="/lab" />}>
          Explore Semantic Grounding
        </Button>
      </div>
    </div>
  );
}
