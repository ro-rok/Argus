/**
 * M10.5 (ARGUS Lab, Evaluation tab): the progression of ARGUS's evaluation
 * rigor -- M7 frozen baseline -> M7.4 structured re-scoring -> M8 real
 * chaos incidents -> M9 model/embedding validation -> M9.6 fault-class
 * expansion -> M9.7 semantic-grounding falsification. Root-cause
 * correctness, category correctness, retrieval success, and semantic
 * support are always kept as separate fields -- never collapsed into one
 * composite score, since no accepted evaluator artifact defines such a
 * composite.
 */

import { M7_4_STRUCTURED_COMPARISON, M7_BASELINE } from "@/lib/lab/evaluation-baseline-data";
import type { MultiScenarioComparison, SemanticGroundingEvalSummary } from "@/lib/investigation/comparison-types";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";
import { deriveFalseSupportDenominator } from "@/lib/investigation/semantic-grounding-metrics";

export interface EvaluationStageView {
  id: string;
  label: string;
  narrative: string;
}

export interface EvaluationLabView {
  m7Baseline: typeof M7_BASELINE;
  m74Structured: typeof M7_4_STRUCTURED_COMPARISON;
  m8RealIncidentCount: number;
  m8FaultClassCount: number;
  m97: { caseCount: number; falseSupportCount: number; falseSupportDenominator: number; overallAccuracy: number; contractVersion: string };
  stages: EvaluationStageView[];
}

export function buildEvaluationLabView(
  groundingSummary: SemanticGroundingEvalSummary,
  multiScenarioComparison: MultiScenarioComparison,
): Maybe<EvaluationLabView> {
  if (multiScenarioComparison.entries.length === 0) {
    return unavailable("The multi-scenario real-incident comparison has no entries -- refusing to compute an M8 incident/fault-class count from an empty corpus.");
  }

  const faultClassCount = new Set(multiScenarioComparison.entries.map((entry) => entry.fault_class)).size;

  const stages: EvaluationStageView[] = [
    { id: "m7", label: "M7 -- Frozen 25-incident benchmark contract", narrative: "ARGUS_E2E_BASELINE_V1: exact root-cause normalization, retrieval Hit@2, calibration (Brier/ECE), and failure-taxonomy scoring over a 25-incident golden dataset. Locked; never re-scored in place." },
    { id: "m7-4", label: "M7.4 -- Structured causal-hypothesis re-scoring", narrative: "The same 24 scored incidents re-evaluated against a structured causal-hypothesis contract instead of free-text root-cause matching -- a paired comparison of scoring methodology, not a new incident sample." },
    { id: "m8", label: "M8 -- Real chaos incidents", narrative: `${multiScenarioComparison.entries.length} real chaos-engineering acceptance runs across ${faultClassCount} distinct fault classes against the real M8.2 testbed -- REAL-INC-001 through REAL-INC-005.` },
    { id: "m9", label: "M9 -- Model and embedding validation", narrative: "A bounded shadow comparison of production (Llama), experimental (gpt-oss), and shadow (GPT-5.5) model behavior, plus an embedding-model/retrieval-method comparison -- see the Models and Retrieval tabs." },
    { id: "m9-6", label: "M9.6 -- Fault-class expansion", narrative: `Chaos-002 (downstream latency/timeout degradation) and chaos-003 (resource pressure/saturation) added to chaos-001's hard-dependency-outage class, producing REAL-INC-004 and REAL-INC-005.` },
    {
      id: "m9-7",
      label: "M9.7 -- Semantic-grounding falsification",
      narrative: `ARGUS_CAUSAL_GROUNDING_V3: a frozen ${groundingSummary.case_count}-case evaluation set measuring whether a structurally grounded (V2) claim is also semantically supported -- see the Grounding tab for the full breakdown.`,
    },
  ];

  return available({
    m7Baseline: M7_BASELINE,
    m74Structured: M7_4_STRUCTURED_COMPARISON,
    m8RealIncidentCount: multiScenarioComparison.entries.length,
    m8FaultClassCount: faultClassCount,
    m97: {
      caseCount: groundingSummary.case_count,
      falseSupportCount: groundingSummary.false_support_count,
      falseSupportDenominator: deriveFalseSupportDenominator(groundingSummary),
      overallAccuracy: groundingSummary.overall_accuracy,
      contractVersion: groundingSummary.contract_version,
    },
    stages,
  });
}
