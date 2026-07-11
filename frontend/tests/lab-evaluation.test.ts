import { describe, expect, it } from "vitest";
import { buildEvaluationLabView } from "@/lib/lab/evaluation";
import { M7_4_STRUCTURED_COMPARISON, M7_BASELINE } from "@/lib/lab/evaluation-baseline-data";
import type { MultiScenarioComparison, SemanticGroundingEvalSummary } from "@/lib/investigation/comparison-types";

import evalSummaryJson from "../public/showcase/semantic-grounding/eval-summary.json";
import multiScenarioJson from "../public/showcase/comparisons/multi_scenario_real_incident_comparison.json";

const evalSummary = evalSummaryJson as unknown as SemanticGroundingEvalSummary;
const multiScenario = multiScenarioJson as unknown as MultiScenarioComparison;

describe("M7_BASELINE static data", () => {
  it("root-cause Hit@1 and category Hit@1 remain distinct metrics with their own denominators", () => {
    expect(M7_BASELINE.rootCauseHitAt1).toEqual({ numerator: 6, denominator: 24, rate: 0.25 });
    expect(M7_BASELINE.categoryHitAt1).toEqual({ numerator: 13, denominator: 24, rate: 0.5416666666666666 });
    expect(M7_BASELINE.rootCauseHitAt1.rate).not.toBe(M7_BASELINE.categoryHitAt1.rate);
  });

  it("retrieval Hit@2 is a separate metric from root-cause/category correctness", () => {
    expect(M7_BASELINE.retrievalHitAt2).toEqual({ numerator: 22, denominator: 24, rate: 0.9166666666666666 });
  });

  it("evidence-reference validity is the literal string 'not_assessable', never coerced to 0", () => {
    expect(M7_BASELINE.evidenceReferenceValidity).toBe("not_assessable");
    expect(M7_BASELINE.evidenceReferenceValidity).not.toBe(0);
  });

  it("evaluation_error_count (1) is distinct from scored_incident_count (24) and incident_count (25)", () => {
    expect(M7_BASELINE.evaluationErrorCount).toBe(1);
    expect(M7_BASELINE.scoredIncidentCount).toBe(24);
    expect(M7_BASELINE.incidentCount).toBe(25);
  });

  it("the M7.4 structured root-cause Hit@1 (9/24) is a distinct metric from M7's root-cause Hit@1 (6/24)", () => {
    expect(M7_4_STRUCTURED_COMPARISON.rootCauseHitAt1).toEqual({ numerator: 9, denominator: 24, rate: 0.375 });
    expect(M7_4_STRUCTURED_COMPARISON.rootCauseHitAt1.rate).not.toBe(M7_BASELINE.rootCauseHitAt1.rate);
  });
});

describe("buildEvaluationLabView against the real bundled artifacts", () => {
  it("computes the M8 real-incident and fault-class counts from the multi-scenario comparison", () => {
    const result = buildEvaluationLabView(evalSummary, multiScenario);
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.m8RealIncidentCount).toBe(5);
    expect(result.value.m8FaultClassCount).toBe(3);
  });

  it("includes the real M9.7 semantic-grounding false-support figures without duplicating the Grounding tab's own computation logic", () => {
    const result = buildEvaluationLabView(evalSummary, multiScenario);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.m97.caseCount).toBe(19);
    expect(result.value.m97.falseSupportCount).toBe(0);
    expect(result.value.m97.falseSupportDenominator).toBe(13);
  });

  it("presents all six stages M7 through M9.7 in order", () => {
    const result = buildEvaluationLabView(evalSummary, multiScenario);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.stages.map((s) => s.id)).toEqual(["m7", "m7-4", "m8", "m9", "m9-6", "m9-7"]);
  });

  it("fails closed on an empty multi-scenario comparison rather than computing a zero-incident M8 count", () => {
    const empty: MultiScenarioComparison = { ...multiScenario, entries: [] };
    const result = buildEvaluationLabView(evalSummary, empty);
    expect(result.available).toBe(false);
  });
});
