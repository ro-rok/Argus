/**
 * Shared confusion-matrix arithmetic for `SemanticGroundingEvalSummary`
 * (`showcase/semantic-grounding/eval-summary.json`). Extracted from
 * `lib/homepage/metrics.ts` (M10.3) so the Lab's Grounding tab (M10.5) reuses
 * the exact same denominator derivation instead of maintaining a second
 * interpretation of the same confusion matrix.
 */

import type { SemanticGroundingEvalSummary } from "./comparison-types";

/**
 * The false-support metric is only meaningful over cases whose EXPECTED
 * verdict was not "supported" -- a case genuinely expected to be supported
 * can never count as a "false support." Summing the counts of every
 * confusion-matrix row where `expected !== "supported"` gives the real
 * denominator (13 for the frozen set) without hardcoding it.
 */
export function deriveFalseSupportDenominator(summary: SemanticGroundingEvalSummary): number {
  return summary.confusion_matrix.filter((entry) => entry.expected !== "supported").reduce((total, entry) => total + entry.count, 0);
}

/**
 * The false-rejection metric is only meaningful over cases whose EXPECTED
 * verdict WAS "supported" -- summing confusion-matrix rows where
 * `expected === "supported"` gives the real denominator (6 for the frozen
 * set).
 */
export function deriveFalseRejectionDenominator(summary: SemanticGroundingEvalSummary): number {
  return summary.confusion_matrix.filter((entry) => entry.expected === "supported").reduce((total, entry) => total + entry.count, 0);
}

/** Cases genuinely expected to be "contradicted" -- the denominator behind
 * `contradiction_detection_accuracy`. */
export function deriveContradictionAssessableCount(summary: SemanticGroundingEvalSummary): number {
  return summary.confusion_matrix.filter((entry) => entry.expected === "contradicted").reduce((total, entry) => total + entry.count, 0);
}

/** Rows where `expected !== "supported"` and the judge nonetheless said
 * "supported" -- the real false-support numerator, derived the same way as
 * the denominator rather than trusted blindly from the summary's own
 * `false_support_count` field (see `crossCheckConfusionMatrix` for why both
 * are computed and compared). */
export function deriveFalseSupportCount(summary: SemanticGroundingEvalSummary): number {
  return summary.confusion_matrix.filter((entry) => entry.expected !== "supported" && entry.actual === "supported").reduce((total, entry) => total + entry.count, 0);
}

export function deriveFalseRejectionCount(summary: SemanticGroundingEvalSummary): number {
  return summary.confusion_matrix.filter((entry) => entry.expected === "supported" && entry.actual !== "supported").reduce((total, entry) => total + entry.count, 0);
}

export function deriveContradictionCorrectCount(summary: SemanticGroundingEvalSummary): number {
  return summary.confusion_matrix.filter((entry) => entry.expected === "contradicted" && entry.actual === "contradicted").reduce((total, entry) => total + entry.count, 0);
}

const RATE_EPSILON = 0.005;

/**
 * The frozen evaluation summary carries both raw confusion-matrix rows AND
 * pre-computed aggregate fields (`false_support_rate`,
 * `false_rejection_rate`, `contradiction_detection_accuracy`). These are two
 * independent claims about the same underlying data; per the Data Integrity
 * Law, this recomputes each rate from the raw matrix and compares it against
 * the summary's own reported rate. A mismatch beyond floating-point
 * tolerance means the artifact is internally inconsistent (e.g. hand-edited
 * without regenerating the matrix) -- callers must fail closed rather than
 * silently trust one field over the other.
 */
export function crossCheckConfusionMatrix(summary: SemanticGroundingEvalSummary): { consistent: true } | { consistent: false; reason: string } {
  const falseSupportDenominator = deriveFalseSupportDenominator(summary);
  const falseRejectionDenominator = deriveFalseRejectionDenominator(summary);
  const contradictionAssessable = deriveContradictionAssessableCount(summary);

  if (falseSupportDenominator > 0) {
    const recomputed = deriveFalseSupportCount(summary) / falseSupportDenominator;
    if (Math.abs(recomputed - summary.false_support_rate) > RATE_EPSILON) {
      return {
        consistent: false,
        reason: `false_support_rate reported as ${summary.false_support_rate} but the confusion_matrix implies ${recomputed.toFixed(4)} (${deriveFalseSupportCount(summary)}/${falseSupportDenominator}).`,
      };
    }
  }
  if (falseRejectionDenominator > 0) {
    const recomputed = deriveFalseRejectionCount(summary) / falseRejectionDenominator;
    if (Math.abs(recomputed - summary.false_rejection_rate) > RATE_EPSILON) {
      return {
        consistent: false,
        reason: `false_rejection_rate reported as ${summary.false_rejection_rate} but the confusion_matrix implies ${recomputed.toFixed(4)} (${deriveFalseRejectionCount(summary)}/${falseRejectionDenominator}).`,
      };
    }
  }
  if (contradictionAssessable > 0) {
    const recomputed = deriveContradictionCorrectCount(summary) / contradictionAssessable;
    if (Math.abs(recomputed - summary.contradiction_detection_accuracy) > RATE_EPSILON) {
      return {
        consistent: false,
        reason: `contradiction_detection_accuracy reported as ${summary.contradiction_detection_accuracy} but the confusion_matrix implies ${recomputed.toFixed(4)} (${deriveContradictionCorrectCount(summary)}/${contradictionAssessable}).`,
      };
    }
  }
  if (contradictionAssessable !== summary.contradiction_assessable_count) {
    return {
      consistent: false,
      reason: `contradiction_assessable_count reported as ${summary.contradiction_assessable_count} but the confusion_matrix implies ${contradictionAssessable}.`,
    };
  }

  return { consistent: true };
}
