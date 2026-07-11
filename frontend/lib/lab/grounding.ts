/**
 * M10.5 (ARGUS Lab, Grounding tab): assembles the frozen 19-case
 * ARGUS_CAUSAL_GROUNDING V2-vs-V3 evaluation summary plus the REAL-INC-001
 * and REAL-INC-005 falsification reports into one presentation model.
 *
 * Every number is derived from `SemanticGroundingEvalSummary`'s own
 * `confusion_matrix` (via `lib/investigation/semantic-grounding-metrics.ts`,
 * shared with the homepage's headline metric) -- never hardcoded. If the
 * summary's own reported rates disagree with what the raw confusion matrix
 * implies, this fails closed with an explicit disagreement reason rather
 * than silently picking one field over the other (Data Integrity Law).
 */

import type { RealInc001Falsification, RealInc005Falsification, SemanticGroundingEvalSummary } from "@/lib/investigation/comparison-types";
import type { LimitationsDocument } from "@/lib/investigation/lab-types";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";
import {
  crossCheckConfusionMatrix,
  deriveContradictionAssessableCount,
  deriveContradictionCorrectCount,
  deriveFalseRejectionDenominator,
  deriveFalseSupportDenominator,
} from "@/lib/investigation/semantic-grounding-metrics";

export interface GroundingFrozenSummary {
  contractVersion: string;
  judgeModelId: string;
  caseCount: number;
  falseSupport: { count: number; denominator: number };
  falseRejection: { count: number; denominator: number };
  contradictionDetection: { accuracy: number; assessableCount: number; correctCount: number };
  deterministicGuardCoverage: number;
  semanticJudgeInvocationRate: number;
  overallAccuracy: number;
  confusionMatrix: SemanticGroundingEvalSummary["confusion_matrix"];
}

export interface FalsificationAssertionView {
  field: string;
  value: string;
  structurallyValid: boolean;
  semanticSupportStatus: string;
  judgeReason: string | null;
  validatorProvenance: string;
}

export interface FalsificationCaseView {
  incidentId: string;
  claimUnderTest: string;
  falsificationResult: string;
  contractVersion: string;
  headlineField: string;
  headlineV2Result: string;
  headlineV3Status: string;
  assertions: FalsificationAssertionView[];
}

export interface GroundingV3StatusInfo {
  optIn: true;
  defaultEnabled: false;
  sourceLimitationId: number;
  limitationTitle: string;
  summary: string;
}

export interface GroundingLabView {
  frozenSummary: GroundingFrozenSummary;
  realInc001: FalsificationCaseView;
  realInc005: FalsificationCaseView;
  v3Status: Maybe<GroundingV3StatusInfo>;
}

const SEMANTIC_JUDGE_REASON_PREFIX = "semantic_judge_reason:";

function extractJudgeReason(reasonCodes: string[]): string | null {
  const code = reasonCodes.find((entry) => entry.startsWith(SEMANTIC_JUDGE_REASON_PREFIX));
  return code ? code.slice(SEMANTIC_JUDGE_REASON_PREFIX.length) : null;
}

function buildFalsificationCaseView(incidentId: string, report: RealInc001Falsification | RealInc005Falsification): FalsificationCaseView {
  return {
    incidentId,
    claimUnderTest: report.claim_under_test,
    falsificationResult: report.falsification_result,
    contractVersion: report.contract_version,
    headlineField: "failure_mechanism",
    headlineV2Result: report.failure_mechanism.v2_grounding_result,
    headlineV3Status: report.failure_mechanism.v3_semantic_support_status,
    assertions: report.all_assertions.map((assertion) => ({
      field: assertion.assertion_field,
      value: assertion.assertion_value,
      structurallyValid: assertion.structural_validity,
      semanticSupportStatus: assertion.semantic_support_status,
      judgeReason: extractJudgeReason(assertion.reason_codes),
      validatorProvenance: assertion.validator_provenance,
    })),
  };
}

const V3_OPT_IN_LIMITATION_SLUG = "semantic-grounding-v3-opt-in-only";

function buildV3Status(limitations: LimitationsDocument | null): Maybe<GroundingV3StatusInfo> {
  if (!limitations) {
    return unavailable("The limitations document was not available -- refusing to assert Semantic Grounding V3's opt-in/default status without a source.");
  }
  const entry = limitations.limitations.find((item) => item.slug === V3_OPT_IN_LIMITATION_SLUG);
  if (!entry) {
    return unavailable(`No limitation entry with slug "${V3_OPT_IN_LIMITATION_SLUG}" was found -- refusing to assert Semantic Grounding V3's opt-in/default status without a source.`);
  }
  return available({
    optIn: true,
    defaultEnabled: false,
    sourceLimitationId: entry.id,
    limitationTitle: entry.title,
    summary: entry.limitation,
  });
}

export function buildGroundingLabView(
  evalSummary: SemanticGroundingEvalSummary,
  realInc001Falsification: RealInc001Falsification,
  realInc005Falsification: RealInc005Falsification,
  limitations: LimitationsDocument | null,
): Maybe<GroundingLabView> {
  const consistency = crossCheckConfusionMatrix(evalSummary);
  if (!consistency.consistent) {
    return unavailable(`The frozen semantic-grounding evaluation summary is internally inconsistent: ${consistency.reason}`);
  }

  const frozenSummary: GroundingFrozenSummary = {
    contractVersion: evalSummary.contract_version,
    judgeModelId: evalSummary.judge_model_id,
    caseCount: evalSummary.case_count,
    falseSupport: { count: evalSummary.false_support_count, denominator: deriveFalseSupportDenominator(evalSummary) },
    falseRejection: { count: evalSummary.false_rejection_count, denominator: deriveFalseRejectionDenominator(evalSummary) },
    contradictionDetection: {
      accuracy: evalSummary.contradiction_detection_accuracy,
      assessableCount: deriveContradictionAssessableCount(evalSummary),
      correctCount: deriveContradictionCorrectCount(evalSummary),
    },
    deterministicGuardCoverage: evalSummary.deterministic_guard_coverage,
    semanticJudgeInvocationRate: evalSummary.semantic_judge_invocation_rate,
    overallAccuracy: evalSummary.overall_accuracy,
    confusionMatrix: evalSummary.confusion_matrix,
  };

  return available({
    frozenSummary,
    realInc001: buildFalsificationCaseView("REAL-INC-001", realInc001Falsification),
    realInc005: buildFalsificationCaseView("REAL-INC-005", realInc005Falsification),
    v3Status: buildV3Status(limitations),
  });
}
