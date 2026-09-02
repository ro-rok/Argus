"use client";

import { useMemo } from "react";
import Link from "next/link";
import { CardTitle, MetaLabel, Body, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { UnavailableState } from "@/components/status/unavailable-state";
import { StatMeasure } from "@/components/primitives/stat-measure";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useMultiScenarioComparison, useSemanticGroundingEvalSummary } from "@/lib/hooks/use-showcase-comparisons";
import { buildEvaluationLabView } from "@/lib/lab/evaluation";
import type { RateFraction } from "@/lib/lab/evaluation-baseline-data";
import { SourceAuthority } from "./source-authority";
import { EngineeringTakeaway } from "./engineering-takeaway";

function Fraction({ label, value }: { label: string; value: RateFraction }) {
  return (
    <StatMeasure
      size="sm"
      label={label}
      value={`${value.numerator} / ${value.denominator}`}
      caption={`${(value.rate * 100).toFixed(1)}%`}
    />
  );
}

function NotAssessable({ label, value }: { label: string; value: string }) {
  return (
    <StatMeasure size="sm" label={label} value={<span className="italic text-text-muted">{value}</span>} />
  );
}

/** M10.5 Phase E / Phase 5: Evaluation tab, the progression of ARGUS's
 * evaluation rigor. Root-cause correctness, category correctness, retrieval
 * success, and semantic support are always kept as separate fields;
 * `not_assessable` is rendered honestly, never coerced to 0. Metrics read as
 * hairline measurements, not a grid of tiles. */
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
            <li key={stage.id} className="flex flex-col gap-1 border-l-2 border-rule-standard pl-4">
              <MetaLabel className="text-text-primary">{stage.label}</MetaLabel>
              <Body className="text-sm">{stage.narrative}</Body>
            </li>
          ))}
        </ol>
      </section>

      <section className="flex flex-col gap-5">
        <MetaLabel>M7: frozen 25-incident baseline &middot; {m7Baseline.evaluatorVersion}</MetaLabel>
        <div className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4">
          <Fraction label="Root-cause Hit@1" value={m7Baseline.rootCauseHitAt1} />
          <Fraction label="Category Hit@1" value={m7Baseline.categoryHitAt1} />
          <Fraction label="Retrieval Hit@2" value={m7Baseline.retrievalHitAt2} />
          <Fraction label="Tool success" value={m7Baseline.toolSuccess} />
          <Fraction label="Evidence sufficiency" value={m7Baseline.evidenceSufficiency} />
          <Fraction label="Escalation rate" value={m7Baseline.escalation} />
          <NotAssessable label="Evidence-reference validity" value={m7Baseline.evidenceReferenceValidity} />
          <StatMeasure
            size="sm"
            label="Incidents"
            value={`${m7Baseline.scoredIncidentCount} / ${m7Baseline.incidentCount}`}
            caption={`scored / total · ${m7Baseline.evaluationErrorCount} evaluation error`}
          />
        </div>
        <div className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4">
          <StatMeasure size="sm" label="Brier score" value={m7Baseline.brierScore.toFixed(4)} />
          <StatMeasure size="sm" label="Expected calibration error" value={m7Baseline.expectedCalibrationError.toFixed(4)} />
          <StatMeasure
            size="sm"
            label="Latency p50 / p95"
            value={`${(m7Baseline.p50LatencyMs / 1000).toFixed(1)}s / ${(m7Baseline.p95LatencyMs / 1000).toFixed(1)}s`}
          />
        </div>

        {isEngineering ? (
          <div className="flex flex-col gap-2">
            <MetaLabel className="text-[0.65rem]">Failure taxonomy counts</MetaLabel>
            <div className="flex flex-wrap gap-2">
              {Object.entries(m7Baseline.failureTaxonomyCounts).map(([key, count]) => (
                <span key={key} className="rounded-full border border-rule-standard px-2 py-0.5 font-mono text-xs text-text-secondary">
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
              availability: "Frozen, locked (baseline_locked: true); hand-transcribed static constant, not fetched over HTTP",
              classification: "evaluator_result",
            }}
          />
        ) : null}
      </section>

      <section className="flex flex-col gap-5">
        <MetaLabel>M7.4: structured causal-hypothesis re-scoring</MetaLabel>
        <Body className="text-sm">
          {`The same ${m74Structured.scoredIncidentCount} scored incidents, re-evaluated with a structured causal-hypothesis contract instead of free-text matching. Root-cause correctness under this contract is a distinct metric from M7's, shown alongside, never merged into one number.`}
        </Body>
        <div className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4">
          <Fraction label="Root-cause Hit@1 (structured)" value={m74Structured.rootCauseHitAt1} />
          <StatMeasure size="sm" label="Grounding-valid rate" value={`${(m74Structured.groundingValidRate * 100).toFixed(1)}%`} />
          <StatMeasure size="sm" label="Field completeness" value={`${(m74Structured.fieldCompletenessRate * 100).toFixed(1)}%`} />
          <StatMeasure size="sm" label="Unresolved" value={String(m74Structured.unresolvedCount)} />
        </div>
      </section>

      <section className="flex flex-col gap-4">
        <MetaLabel>M9.7: semantic-grounding falsification</MetaLabel>
        <div className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4">
          <Fraction
            label="False-support cases"
            value={{
              numerator: m97.falseSupportCount,
              denominator: m97.falseSupportDenominator,
              rate: m97.falseSupportDenominator > 0 ? m97.falseSupportCount / m97.falseSupportDenominator : 0,
            }}
          />
          <StatMeasure
            size="sm"
            label="Overall accuracy"
            value={`${(m97.overallAccuracy * 100).toFixed(1)}%`}
            caption={`${m97.caseCount} frozen cases`}
          />
        </div>
        <Link href="/lab?tab=grounding" className="text-sm text-text-secondary underline underline-offset-4 hover:text-text-primary">
          See the full V2-vs-V3 breakdown in Grounding &rarr;
        </Link>
        {isEngineering ? <IdentifierLabel>{m97.contractVersion}</IdentifierLabel> : null}
      </section>

      <EngineeringTakeaway>
        ARGUS does not collapse retrieval success, category correctness, exact root-cause correctness, calibration, and semantic support into one misleading accuracy number;
        each is measured, reported, and shown separately, with `not_assessable`/`not_available` figures kept distinct from a numeric zero.
      </EngineeringTakeaway>
    </div>
  );
}
