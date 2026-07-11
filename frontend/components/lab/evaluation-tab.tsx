"use client";

import { useMemo } from "react";
import Link from "next/link";
import { CardTitle, MetaLabel, Body, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { UnavailableState } from "@/components/status/unavailable-state";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useMultiScenarioComparison, useSemanticGroundingEvalSummary } from "@/lib/hooks/use-showcase-comparisons";
import { buildEvaluationLabView } from "@/lib/lab/evaluation";
import type { RateFraction } from "@/lib/lab/evaluation-baseline-data";
import { SourceAuthority } from "./source-authority";
import { EngineeringTakeaway } from "./engineering-takeaway";

function Fraction({ label, value }: { label: string; value: RateFraction }) {
  return (
    <div className="flex flex-col gap-1 rounded-lg border border-border-subtle bg-surface p-3">
      <MetaLabel className="text-[0.65rem]">{label}</MetaLabel>
      <span className="font-mono text-xl text-text-primary">
        {value.numerator} / {value.denominator}
      </span>
      <Caption>{(value.rate * 100).toFixed(1)}%</Caption>
    </div>
  );
}

function NotAssessable({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-1 rounded-lg border border-dashed border-border-subtle bg-surface p-3">
      <MetaLabel className="text-[0.65rem]">{label}</MetaLabel>
      <span className="font-mono text-sm italic text-text-muted">{value}</span>
    </div>
  );
}

/** M10.5 Phase E: Evaluation tab -- the progression of ARGUS's evaluation
 * rigor. Root-cause correctness, category correctness, retrieval success,
 * and semantic support are always kept as separate fields; `not_assessable`
 * is rendered honestly, never coerced to 0. */
export function EvaluationTab() {
  const groundingQuery = useSemanticGroundingEvalSummary();
  const multiScenarioQuery = useMultiScenarioComparison();
  const { isEngineering } = usePresentationMode();

  const labView = useMemo(() => {
    if (!groundingQuery.data || !multiScenarioQuery.data) return null;
    return buildEvaluationLabView(groundingQuery.data, multiScenarioQuery.data);
  }, [groundingQuery.data, multiScenarioQuery.data]);

  if (groundingQuery.isLoading || multiScenarioQuery.isLoading) {
    return <LoadingState label="Loading evaluation artifacts…" />;
  }
  if (groundingQuery.isError || multiScenarioQuery.isError) {
    return <ErrorState description="One or more evaluation artifacts failed to load." />;
  }
  if (!labView) {
    return <LoadingState label="Assembling evaluation view…" />;
  }
  if (!labView.available) {
    return <UnavailableState reason={labView.reason} />;
  }

  const { m7Baseline, m74Structured, m97, stages } = labView.value;

  return (
    <div className="flex flex-col gap-10">
      <section className="flex flex-col gap-4">
        <CardTitle>The progression of ARGUS&apos;s evaluation rigor</CardTitle>
        <ol className="flex flex-col gap-3">
          {stages.map((stage) => (
            <li key={stage.id} className="flex flex-col gap-1 border-l-2 border-border-subtle pl-4">
              <MetaLabel className="text-text-primary">{stage.label}</MetaLabel>
              <Body className="text-sm">{stage.narrative}</Body>
            </li>
          ))}
        </ol>
      </section>

      <section className="flex flex-col gap-4">
        <MetaLabel>M7 -- frozen 25-incident baseline &middot; {m7Baseline.evaluatorVersion}</MetaLabel>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Fraction label="Root-cause Hit@1" value={m7Baseline.rootCauseHitAt1} />
          <Fraction label="Category Hit@1" value={m7Baseline.categoryHitAt1} />
          <Fraction label="Retrieval Hit@2" value={m7Baseline.retrievalHitAt2} />
          <Fraction label="Tool success" value={m7Baseline.toolSuccess} />
          <Fraction label="Evidence sufficiency" value={m7Baseline.evidenceSufficiency} />
          <Fraction label="Escalation rate" value={m7Baseline.escalation} />
          <NotAssessable label="Evidence-reference validity" value={m7Baseline.evidenceReferenceValidity} />
          <div className="flex flex-col gap-1 rounded-lg border border-border-subtle bg-surface p-3">
            <MetaLabel className="text-[0.65rem]">Incidents</MetaLabel>
            <span className="font-mono text-xl text-text-primary">
              {m7Baseline.scoredIncidentCount} scored / {m7Baseline.incidentCount} total
            </span>
            <Caption>{m7Baseline.evaluationErrorCount} evaluation error</Caption>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="flex flex-col gap-1 rounded-lg border border-border-subtle bg-surface p-3">
            <MetaLabel className="text-[0.65rem]">Brier score</MetaLabel>
            <span className="font-mono text-lg text-text-primary">{m7Baseline.brierScore.toFixed(4)}</span>
          </div>
          <div className="flex flex-col gap-1 rounded-lg border border-border-subtle bg-surface p-3">
            <MetaLabel className="text-[0.65rem]">Expected calibration error</MetaLabel>
            <span className="font-mono text-lg text-text-primary">{m7Baseline.expectedCalibrationError.toFixed(4)}</span>
          </div>
          <div className="flex flex-col gap-1 rounded-lg border border-border-subtle bg-surface p-3">
            <MetaLabel className="text-[0.65rem]">Latency p50 / p95</MetaLabel>
            <span className="font-mono text-lg text-text-primary">
              {(m7Baseline.p50LatencyMs / 1000).toFixed(1)}s / {(m7Baseline.p95LatencyMs / 1000).toFixed(1)}s
            </span>
          </div>
        </div>

        {isEngineering ? (
          <div className="flex flex-col gap-2">
            <MetaLabel className="text-[0.65rem]">Failure taxonomy counts</MetaLabel>
            <div className="flex flex-wrap gap-2">
              {Object.entries(m7Baseline.failureTaxonomyCounts).map(([key, count]) => (
                <span key={key} className="rounded-full border border-border-subtle px-2 py-0.5 font-mono text-xs text-text-secondary">
                  {key}: {count}
                </span>
              ))}
            </div>
            <Caption>Not assessed: {m7Baseline.restrictedNotAssessed.join(", ")}</Caption>
          </div>
        ) : null}

        {isEngineering ? (
          <SourceAuthority
            info={{
              artifact: "backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/summary.json",
              contract: m7Baseline.evaluatorVersion,
              availability: "Frozen, locked (baseline_locked: true) -- hand-transcribed static constant, not fetched over HTTP",
              classification: "evaluator_result",
            }}
          />
        ) : null}
      </section>

      <section className="flex flex-col gap-4">
        <MetaLabel>M7.4 -- structured causal-hypothesis re-scoring</MetaLabel>
        <Body className="text-sm">
          The same {m74Structured.scoredIncidentCount} scored incidents, re-evaluated with a structured causal-hypothesis contract instead of free-text matching. Root-cause
          correctness under this contract is a distinct metric from M7&apos;s -- shown alongside, never merged into one number.
        </Body>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Fraction label="Root-cause Hit@1 (structured)" value={m74Structured.rootCauseHitAt1} />
          <div className="flex flex-col gap-1 rounded-lg border border-border-subtle bg-surface p-3">
            <MetaLabel className="text-[0.65rem]">Grounding-valid rate</MetaLabel>
            <span className="font-mono text-xl text-text-primary">{(m74Structured.groundingValidRate * 100).toFixed(1)}%</span>
          </div>
          <div className="flex flex-col gap-1 rounded-lg border border-border-subtle bg-surface p-3">
            <MetaLabel className="text-[0.65rem]">Field completeness</MetaLabel>
            <span className="font-mono text-xl text-text-primary">{(m74Structured.fieldCompletenessRate * 100).toFixed(1)}%</span>
          </div>
          <div className="flex flex-col gap-1 rounded-lg border border-border-subtle bg-surface p-3">
            <MetaLabel className="text-[0.65rem]">Unresolved</MetaLabel>
            <span className="font-mono text-xl text-text-primary">{m74Structured.unresolvedCount}</span>
          </div>
        </div>
      </section>

      <section className="flex flex-col gap-3">
        <MetaLabel>M9.7 -- semantic-grounding falsification</MetaLabel>
        <div className="flex flex-wrap gap-3">
          <Fraction label="False-support cases" value={{ numerator: m97.falseSupportCount, denominator: m97.falseSupportDenominator, rate: m97.falseSupportDenominator > 0 ? m97.falseSupportCount / m97.falseSupportDenominator : 0 }} />
          <div className="flex flex-col gap-1 rounded-lg border border-border-subtle bg-surface p-3">
            <MetaLabel className="text-[0.65rem]">Overall accuracy</MetaLabel>
            <span className="font-mono text-xl text-text-primary">{(m97.overallAccuracy * 100).toFixed(1)}%</span>
            <Caption>{m97.caseCount} frozen cases</Caption>
          </div>
        </div>
        <Link href="/lab?tab=grounding" className="text-sm text-text-secondary underline underline-offset-4 hover:text-text-primary">
          See the full V2-vs-V3 breakdown in Grounding &rarr;
        </Link>
        {isEngineering ? <IdentifierLabel>{m97.contractVersion}</IdentifierLabel> : null}
      </section>

      <EngineeringTakeaway>
        ARGUS does not collapse retrieval success, category correctness, exact root-cause correctness, calibration, and semantic support into one misleading accuracy number --
        each is measured, reported, and shown separately, with `not_assessable`/`not_available` figures kept distinct from a numeric zero.
      </EngineeringTakeaway>
    </div>
  );
}
