"""M7.2 Phase 3: confidence calibration metrics.

Consumes exactly the `(p, y)` pairs the frozen M7.1 `calibration_target()`
contract (`evaluations.calibration`) selects -- this module does not
reinterpret or widen that selection rule in any way. It also does not touch
`app.domain.confidence.score_confidence()`; `deterministic_confidence` on each
record is treated as an opaque, already-computed number.

A record whose `deterministic_confidence` is present but outside `[0, 1]`
violates the production confidence contract. `calibration.calibration_target()`
already excludes such a record from calibration (returns `None`); this module
additionally surfaces *which* records were excluded for that specific reason
(`confidence_contract_violations`) so a run report can flag a contract
violation instead of silently shrinking its calibration denominator with no
explanation. Values are never clamped into range.
"""

from dataclasses import dataclass

from evaluations.calibration import CalibrationTarget, calibration_target
from evaluations.normalization import UNRESOLVED
from evaluations.schemas import IncidentEvaluationRecord
from evaluations.thresholds import HIGH_CONFIDENCE_THRESHOLD

SELECTIVE_ACCURACY_CUTOFFS: tuple[float, ...] = (0.50, 0.60, 0.70, 0.80, 0.90)

# New M7.2 analysis-only banding scheme (additive -- does not modify or replace
# thresholds.HIGH_CONFIDENCE_THRESHOLD, which anchors the "high" band's floor).
# Like HIGH_CONFIDENCE_THRESHOLD itself, these are frozen before any live
# prediction is inspected and are never fed back into production code.
CONFIDENCE_BANDS: tuple[tuple[str, float, float], ...] = (
    ("low", 0.0, 0.5),
    ("medium", 0.5, HIGH_CONFIDENCE_THRESHOLD),
    ("high", HIGH_CONFIDENCE_THRESHOLD, 1.0),
)


def confidence_contract_violations(records: list[IncidentEvaluationRecord]) -> list[str]:
    """incident_ids whose `deterministic_confidence` is present but outside
    `[0, 1]` -- a production confidence-contract violation, not a missing
    value. Never clamped; always reported explicitly."""
    return sorted(
        r.incident_id
        for r in records
        if r.deterministic_confidence is not None and not (0.0 <= r.deterministic_confidence <= 1.0)
    )


def calibration_pairs(records: list[IncidentEvaluationRecord]) -> list[CalibrationTarget]:
    pairs = []
    for record in records:
        target = calibration_target(record)
        if target is not None:
            pairs.append(target)
    return pairs


def brier_score(pairs: list[CalibrationTarget]) -> float | None:
    """mean((p - y)^2). `None` (not 0.0) when there is nothing to calibrate --
    an empty calibration population is a data-availability fact, not a perfect
    score."""
    if not pairs:
        return None
    return sum((pair.p - pair.y) ** 2 for pair in pairs) / len(pairs)


@dataclass(frozen=True)
class ECEBin:
    lower_bound: float
    upper_bound: float
    lower_inclusive: bool
    upper_inclusive: bool
    count: int
    mean_confidence: float
    empirical_accuracy: float
    calibration_gap: float
    weighted_contribution: float

    def as_dict(self) -> dict:
        return {
            "lower_bound": self.lower_bound,
            "upper_bound": self.upper_bound,
            "lower_inclusive": self.lower_inclusive,
            "upper_inclusive": self.upper_inclusive,
            "count": self.count,
            "mean_confidence": self.mean_confidence,
            "empirical_accuracy": self.empirical_accuracy,
            "calibration_gap": self.calibration_gap,
            "weighted_contribution": self.weighted_contribution,
        }


@dataclass(frozen=True)
class ECEResult:
    ece: float | None
    bins: list[ECEBin]

    def as_dict(self) -> dict:
        return {"ece": self.ece, "bins": [b.as_dict() for b in self.bins]}


def _bin_index(p: float, n_bins: int = 10) -> int:
    """10 equal-width bins over [0, 1]: [0.0,0.1), [0.1,0.2), ..., [0.9,1.0]
    (the last bin is closed on both ends so p == 1.0 has a home). `p` is
    guaranteed in [0, 1] by `calibration_target()` before it ever reaches here."""
    return min(int(p * n_bins), n_bins - 1)


def expected_calibration_error(pairs: list[CalibrationTarget], n_bins: int = 10) -> ECEResult:
    """10 equal-width bins over [0, 1]. ECE is the weighted average of each
    non-empty bin's absolute |mean_confidence - empirical_accuracy| gap,
    weighted by the bin's share of the total population. Empty bins are
    omitted from the report entirely (not reported as a zero-count row)."""
    if not pairs:
        return ECEResult(ece=None, bins=[])

    buckets: list[list[CalibrationTarget]] = [[] for _ in range(n_bins)]
    for pair in pairs:
        buckets[_bin_index(pair.p, n_bins)].append(pair)

    total = len(pairs)
    bins: list[ECEBin] = []
    weighted_sum = 0.0
    for index, bucket in enumerate(buckets):
        if not bucket:
            continue
        lower = index / n_bins
        upper = (index + 1) / n_bins
        mean_confidence = sum(p.p for p in bucket) / len(bucket)
        empirical_accuracy = sum(p.y for p in bucket) / len(bucket)
        gap = abs(mean_confidence - empirical_accuracy)
        weight = len(bucket) / total
        weighted_contribution = weight * gap
        weighted_sum += weighted_contribution
        bins.append(ECEBin(
            lower_bound=lower,
            upper_bound=upper,
            lower_inclusive=True,
            upper_inclusive=(index == n_bins - 1),
            count=len(bucket),
            mean_confidence=mean_confidence,
            empirical_accuracy=empirical_accuracy,
            calibration_gap=gap,
            weighted_contribution=weighted_contribution,
        ))
    return ECEResult(ece=weighted_sum, bins=bins)


@dataclass(frozen=True)
class ConfidenceBandResult:
    name: str
    lower_bound: float
    upper_bound: float
    lower_inclusive: bool
    upper_inclusive: bool
    count: int
    mean_confidence: float | None
    accuracy: float | None
    confidence_gap: float | None

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "lower_bound": self.lower_bound,
            "upper_bound": self.upper_bound,
            "lower_inclusive": self.lower_inclusive,
            "upper_inclusive": self.upper_inclusive,
            "count": self.count,
            "mean_confidence": self.mean_confidence,
            "accuracy": self.accuracy,
            "confidence_gap": self.confidence_gap,
        }


def confidence_bands(pairs: list[CalibrationTarget], bands: tuple[tuple[str, float, float], ...] = CONFIDENCE_BANDS) -> list[ConfidenceBandResult]:
    """Bands are half-open [lower, upper) except the final band, which is
    closed at 1.0 (matches ECE's boundary convention) -- `lower_inclusive` is
    always True, `upper_inclusive` is True only for the final band."""
    results = []
    for index, (name, lower, upper) in enumerate(bands):
        is_last = index == len(bands) - 1
        members = [p for p in pairs if (lower <= p.p < upper) or (is_last and p.p == upper)]
        if not members:
            results.append(ConfidenceBandResult(
                name=name, lower_bound=lower, upper_bound=upper,
                lower_inclusive=True, upper_inclusive=is_last,
                count=0, mean_confidence=None, accuracy=None, confidence_gap=None,
            ))
            continue
        mean_confidence = sum(p.p for p in members) / len(members)
        accuracy = sum(p.y for p in members) / len(members)
        results.append(ConfidenceBandResult(
            name=name, lower_bound=lower, upper_bound=upper,
            lower_inclusive=True, upper_inclusive=is_last,
            count=len(members),
            mean_confidence=mean_confidence, accuracy=accuracy, confidence_gap=abs(mean_confidence - accuracy),
        ))
    return results


@dataclass(frozen=True)
class SelectiveAccuracyResult:
    cutoff: float
    selected_count: int
    coverage: float | None
    selected_accuracy: float | None
    correct_count: int

    def as_dict(self) -> dict:
        return {
            "cutoff": self.cutoff,
            "selected_count": self.selected_count,
            "coverage": self.coverage,
            "selected_accuracy": self.selected_accuracy,
            "correct_count": self.correct_count,
        }


def selective_accuracy(pairs: list[CalibrationTarget], cutoffs: tuple[float, ...] = SELECTIVE_ACCURACY_CUTOFFS) -> list[SelectiveAccuracyResult]:
    """For each fixed cutoff, restrict to predictions with confidence >= cutoff
    ('selected') and report coverage (selected / total) and accuracy within the
    selected subset. These cutoffs are frozen for this pass -- do not change
    them once results exist (see the M7.2 brief)."""
    total = len(pairs)
    results = []
    for cutoff in cutoffs:
        selected = [p for p in pairs if p.p >= cutoff]
        correct = sum(1 for p in selected if p.y == 1)
        coverage = (len(selected) / total) if total else None
        selected_accuracy = (correct / len(selected)) if selected else None
        results.append(SelectiveAccuracyResult(cutoff=cutoff, selected_count=len(selected), coverage=coverage, selected_accuracy=selected_accuracy, correct_count=correct))
    return results


@dataclass(frozen=True)
class ConfidentlyWrongResult:
    confidently_wrong_among_scored: dict
    wrong_among_high_confidence: dict
    threshold: float

    def as_dict(self) -> dict:
        return {
            "confidently_wrong_among_scored": self.confidently_wrong_among_scored,
            "wrong_among_high_confidence": self.wrong_among_high_confidence,
            "threshold": self.threshold,
        }


def confidently_wrong(pairs: list[CalibrationTarget], threshold: float = HIGH_CONFIDENCE_THRESHOLD) -> ConfidentlyWrongResult:
    """Two distinct denominators, both reported, per the M7.2 brief:
      1. confidently wrong among ALL scored (calibration-eligible) incidents
      2. wrong among only the HIGH-CONFIDENCE subset (p >= threshold)
    These answer different questions and must not be conflated into one rate.
    """
    total = len(pairs)
    high_confidence = [p for p in pairs if p.p >= threshold]
    confidently_wrong_count = sum(1 for p in high_confidence if p.y == 0)

    among_scored = {
        "numerator": confidently_wrong_count,
        "denominator": total,
        "rate": (confidently_wrong_count / total) if total else None,
    }
    among_high_confidence = {
        "numerator": confidently_wrong_count,
        "denominator": len(high_confidence),
        "rate": (confidently_wrong_count / len(high_confidence)) if high_confidence else None,
    }
    return ConfidentlyWrongResult(confidently_wrong_among_scored=among_scored, wrong_among_high_confidence=among_high_confidence, threshold=threshold)


@dataclass(frozen=True)
class OverconfidentFailure:
    incident_id: str
    expected_root_cause_label: str
    predicted_root_cause_label: str
    root_cause_normalization_provenance: str
    deterministic_confidence: float
    retrieval_hit_at_2: bool | None
    evidence_sufficient: bool | None
    tool_failure_count: int
    failure_categories: list[str]

    def as_dict(self) -> dict:
        return {
            "incident_id": self.incident_id,
            "expected_root_cause_label": self.expected_root_cause_label,
            "predicted_root_cause_label": self.predicted_root_cause_label,
            "root_cause_normalization_provenance": self.root_cause_normalization_provenance,
            "deterministic_confidence": self.deterministic_confidence,
            "retrieval_hit_at_2": self.retrieval_hit_at_2,
            "evidence_sufficient": self.evidence_sufficient,
            "tool_failure_count": self.tool_failure_count,
            "failure_categories": self.failure_categories,
        }


def overconfident_failures(records: list[IncidentEvaluationRecord]) -> list[OverconfidentFailure]:
    """Deterministic ranked list of wrong predictions: confidence descending,
    incident_id ascending as a stable tie-breaker. 'Wrong' means the record has
    a valid calibration target with y=0 (wrong-but-resolved or unresolved) --
    the same population `calibration_target()` would score against y=0."""
    wrong = []
    for record in records:
        target = calibration_target(record)
        if target is not None and target.y == 0:
            wrong.append(record)
    wrong.sort(key=lambda r: (-r.deterministic_confidence, r.incident_id))
    return [
        OverconfidentFailure(
            incident_id=r.incident_id,
            expected_root_cause_label=r.expected_root_cause_label,
            predicted_root_cause_label=r.predicted_root_cause_label,
            root_cause_normalization_provenance=r.root_cause_normalization_provenance,
            deterministic_confidence=r.deterministic_confidence,
            retrieval_hit_at_2=r.retrieval_hit_at_2,
            evidence_sufficient=r.evidence_sufficient,
            tool_failure_count=r.tool_failure_count,
            failure_categories=list(r.failure_categories),
        )
        for r in wrong
    ]
