/**
 * M10.5 (ARGUS Lab, Evaluation tab): the frozen M7/M7.4 golden-incident
 * evaluation figures.
 *
 * These two runs (`backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/summary.json`
 * and `backend/evaluations/comparisons/argus-e2e-causal-comparison-v1-live-run-1/structured_summary.json`)
 * are `baseline_locked: true` / frozen, hash-anchored evaluation artifacts
 * that predate the M10.2+ showcase-bundling pipeline and are not served by
 * any API route (they live under `backend/evaluations/`, not
 * `backend/app`). Rather than adding a new backend endpoint or hand-copying
 * them into the `showcase/` package outside its own generator script, the
 * exact field values below are transcribed verbatim from those two frozen
 * files (every number was read directly from the source JSON, not
 * estimated) -- the same "hand-authored, source-cited static constant"
 * pattern already used by `lib/homepage/architecture-teaser.ts`. Because
 * both runs are locked, this data cannot drift out from under a future
 * evaluation re-run the way a live-fetched artifact could.
 *
 * Source: backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/summary.json
 *         backend/evaluations/comparisons/argus-e2e-causal-comparison-v1-live-run-1/structured_summary.json
 */

export interface RateFraction {
  numerator: number;
  denominator: number;
  rate: number;
}

export const M7_BASELINE = {
  evaluatorVersion: "ARGUS_E2E_BASELINE_V1",
  evaluationRunId: "argus-e2e-baseline-v1-live-run-1",
  baselineLocked: true,
  timestamp: "2026-07-06T12:48:50.601957+00:00",
  incidentCount: 25,
  scoredIncidentCount: 24,
  evaluationErrorCount: 1,
  rootCauseHitAt1: { numerator: 6, denominator: 24, rate: 0.25 } satisfies RateFraction,
  categoryHitAt1: { numerator: 13, denominator: 24, rate: 0.5416666666666666 } satisfies RateFraction,
  retrievalHitAt2: { numerator: 22, denominator: 24, rate: 0.9166666666666666 } satisfies RateFraction,
  toolSuccess: { numerator: 105, denominator: 105, rate: 1.0 } satisfies RateFraction,
  evidenceSufficiency: { numerator: 23, denominator: 24, rate: 0.9583333333333334 } satisfies RateFraction,
  escalation: { numerator: 1, denominator: 24, rate: 0.041666666666666664 } satisfies RateFraction,
  brierScore: 0.2662962962962963,
  expectedCalibrationError: 0.2847222222222223,
  p50LatencyMs: 31698.577300005127,
  p95LatencyMs: 62878.88890001626,
  /** Deliberately NOT a number -- the evaluator itself marks this
   * `not_assessable` (no stable claim-to-evidence-item identifier exists on
   * the frozen M7.1 schema). Never render as 0. */
  evidenceReferenceValidity: "not_assessable" as const,
  failureTaxonomyCounts: {
    confidently_wrong: 0,
    evaluation_failure: 1,
    expected_live_state_limitation: 1,
    insufficient_evidence: 1,
    prediction_unresolved: 16,
    provider_failure: 0,
    retrieval_miss: 2,
    tool_execution_failure: 0,
    unsupported_hypothesis: 1,
    wrong_root_cause: 18,
  },
  /** Two of the taxonomy's restricted sub-categories were never assessed at
   * all in this run -- kept as the literal string, never coerced to 0. */
  restrictedNotAssessed: ["correct_hypothesis_bad_action", "wrong_tool_selection"] as const,
  categoryBreakdown: {
    ai_cost_latency: { correctCount: 0, incidentCount: 1, accuracy: 0.0 },
    ai_hallucination: { correctCount: 0, incidentCount: 1, accuracy: 0.0 },
    ai_prompt_injection: { correctCount: 1, incidentCount: 1, accuracy: 1.0 },
    ai_prompt_regression: { correctCount: 0, incidentCount: 1, accuracy: 0.0 },
    ai_retrieval_degradation: { correctCount: 1, incidentCount: 1, accuracy: 1.0 },
    cascading_failure: { correctCount: 1, incidentCount: 3, accuracy: 0.3333333333333333 },
    config_drift: { correctCount: 1, incidentCount: 4, accuracy: 0.25 },
    dependency_outage: { correctCount: 0, incidentCount: 3, accuracy: 0.0 },
    deploy_regression: { correctCount: 1, incidentCount: 4, accuracy: 0.25 },
    resource_exhaustion: { correctCount: 1, incidentCount: 5, accuracy: 0.2 },
  },
  serviceBreakdown: {
    "cart-service": { correctCount: 3, incidentCount: 4, accuracy: 0.75 },
    "checkout-service": { correctCount: 0, incidentCount: 4, accuracy: 0.0 },
    "payment-service": { correctCount: 0, incidentCount: 3, accuracy: 0.0 },
    "product-catalog-service": { correctCount: 0, incidentCount: 4, accuracy: 0.0 },
    "shipping-service": { correctCount: 1, incidentCount: 4, accuracy: 0.25 },
    "support-assistant-service": { correctCount: 2, incidentCount: 5, accuracy: 0.4 },
  },
};

/** M7.4: the structured-causal-hypothesis re-scoring of the same 24 scored
 * incidents (a paired comparison, not an independent new sample -- see
 * `showcase/limitations.json` #3). */
export const M7_4_STRUCTURED_COMPARISON = {
  comparisonRunId: "argus-e2e-causal-comparison-v1-live-run-1",
  scoredIncidentCount: 24,
  rootCauseHitAt1: { numerator: 9, denominator: 24, rate: 0.375 } satisfies RateFraction,
  groundingValidRate: 0.9583333333333334,
  fieldCompletenessRate: 0.9166666666666666,
  invalidOrDegradedCount: 0,
  ambiguousCount: 1,
  unresolvedCount: 12,
  perFieldAvailability: {
    component: 1.0,
    consequence: 1.0,
    dependency: 0.6666666666666666,
    mechanism: 1.0,
    trigger: 0.9166666666666666,
  },
  confidenceGroundedVsUngroundedSeparation: {
    groundedCount: 23,
    groundedMean: 0.6179883160317943,
    ungroundedCount: 1,
    ungroundedMean: 0.40833333333333344,
    gap: 0.20965498269846083,
  },
};
