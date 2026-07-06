"""Frozen calibration record-selection/target contract (Fix 2).

Defines, for a single `IncidentEvaluationRecord`, whether it contributes to
confidence-calibration metrics (Brier score, ECE, confidence bands, selective
accuracy) in a future evaluator version, and if so, its `(p, y)` pair. This module
does NOT compute Brier score, ECE, or any aggregate itself -- that is M7.2 metric-
engine work. It only freezes which records count and what target they contribute,
so that decision cannot drift once live predictions are inspected.

Corrected in the M7.1 correction pass: the original M7.1 pass excluded `unresolved`
predictions from calibration entirely, which silently removed failed predictions
from the denominator and biased Brier/ECE optimistic. An unresolved (or ambiguous,
which normalizes to the same `unresolved` provenance -- see
`evaluations.normalization`) root-cause prediction is a FAILED prediction, not
missing calibration data, and now contributes `y=0` like any other wrong answer.
"""

from dataclasses import dataclass

from evaluations.normalization import UNRESOLVED
from evaluations.schemas import IncidentEvaluationRecord


@dataclass(frozen=True)
class CalibrationTarget:
    p: float  # deterministic_confidence
    y: int  # 1 if exact root cause correct, else 0


def calibration_target(record: IncidentEvaluationRecord) -> CalibrationTarget | None:
    """Return the `(p, y)` pair this record contributes to calibration, or `None`
    if the record must be excluded entirely.

    Exclusion is narrow and deliberate -- only these two cases:
      * A fatal evaluation error prevented scoring at all (`record.evaluation_errors`
        is non-empty) -- there is genuinely nothing to calibrate.
      * `deterministic_confidence` is missing or outside `[0, 1]` -- the production
        confidence contract was violated or never produced; this is an evaluator/
        production defect to investigate, not a data point to average in silently.

    Everything else contributes, including:
      * root cause correct -> y=1
      * root cause wrong (but a label was resolved) -> y=0
      * root cause normalization `unresolved` (no unique label, including the
        ambiguous multiple-match case, which shares the same `unresolved`
        provenance) -> y=0, because a model that could not be scored as correct
        was, in fact, not correct.
    """
    if record.evaluation_errors:
        return None
    if record.deterministic_confidence is None:
        return None
    if not (0.0 <= record.deterministic_confidence <= 1.0):
        return None

    if record.root_cause_normalization_provenance == UNRESOLVED:
        return CalibrationTarget(p=record.deterministic_confidence, y=0)

    return CalibrationTarget(p=record.deterministic_confidence, y=1 if record.root_cause_correct else 0)
