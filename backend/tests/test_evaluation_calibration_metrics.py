"""M7.2 Phase 3 tests: confidence calibration metrics (Brier, ECE, confidence
bands, selective accuracy, confidently-wrong, overconfident-failure ordering).

Pure unit tests over `evaluations.calibration.CalibrationTarget` pairs and
hand-built `IncidentEvaluationRecord` instances -- no live provider.
"""

import pytest

from evaluations import calibration_metrics
from evaluations.calibration import CalibrationTarget
from evaluations.schemas import IncidentEvaluationRecord


def _record(**overrides) -> IncidentEvaluationRecord:
    base = dict(
        evaluator_version="ARGUS_E2E_OFFLINE_FIXTURE_V1",
        evaluation_run_id="run-0001",
        incident_id="INC-001",
        service="checkout-service",
        expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
        predicted_root_cause_label="checkout_promo_code_null_pointer_deploy",
        root_cause_normalization_provenance="deterministic_keyword",
        root_cause_correct=True,
        decision_status="no_action_reported",
        deterministic_confidence=0.5,
    )
    base.update(overrides)
    return IncidentEvaluationRecord(**base)


# ---------------------------------------------------------------------------
# Confidence contract violations
# ---------------------------------------------------------------------------


def test_confidence_contract_violation_detected_and_not_clamped():
    records = [_record(incident_id="INC-001", deterministic_confidence=1.5)]
    violations = calibration_metrics.confidence_contract_violations(records)
    assert violations == ["INC-001"]
    # Never clamped -- calibration_pairs must exclude it entirely, not silently fix it to 1.0
    assert calibration_metrics.calibration_pairs(records) == []


def test_no_violation_for_in_range_confidence():
    records = [_record(incident_id="INC-001", deterministic_confidence=0.42)]
    assert calibration_metrics.confidence_contract_violations(records) == []


# ---------------------------------------------------------------------------
# Brier score
# ---------------------------------------------------------------------------


def test_brier_score_empty_is_none():
    assert calibration_metrics.brier_score([]) is None


def test_brier_score_exact_values():
    pairs = [CalibrationTarget(p=0.8, y=1), CalibrationTarget(p=0.2, y=0)]
    # mean((0.8-1)^2, (0.2-0)^2) = mean(0.04, 0.04) = 0.04
    assert calibration_metrics.brier_score(pairs) == pytest.approx(0.04)


def test_brier_score_perfect_calibration_is_zero():
    pairs = [CalibrationTarget(p=1.0, y=1), CalibrationTarget(p=0.0, y=0)]
    assert calibration_metrics.brier_score(pairs) == 0.0


def test_brier_score_worst_case_is_one():
    pairs = [CalibrationTarget(p=1.0, y=0), CalibrationTarget(p=0.0, y=1)]
    assert calibration_metrics.brier_score(pairs) == 1.0


# ---------------------------------------------------------------------------
# ECE + bin boundaries
# ---------------------------------------------------------------------------


def test_ece_empty_is_none_with_no_bins():
    result = calibration_metrics.expected_calibration_error([])
    assert result.ece is None
    assert result.bins == []


@pytest.mark.parametrize("p,expected_bin_lower,expected_bin_upper", [
    (0.0, 0.0, 0.1),
    (0.1, 0.1, 0.2),
    (0.9, 0.9, 1.0),
    (1.0, 0.9, 1.0),
])
def test_ece_bin_boundaries(p, expected_bin_lower, expected_bin_upper):
    result = calibration_metrics.expected_calibration_error([CalibrationTarget(p=p, y=1)])
    assert len(result.bins) == 1
    bin_ = result.bins[0]
    assert bin_.lower_bound == pytest.approx(expected_bin_lower)
    assert bin_.upper_bound == pytest.approx(expected_bin_upper)
    assert bin_.count == 1


def test_ece_last_bin_is_closed_on_both_ends_others_are_half_open():
    result = calibration_metrics.expected_calibration_error([CalibrationTarget(p=0.95, y=1), CalibrationTarget(p=1.0, y=0)])
    # both 0.95 and 1.0 land in the [0.9, 1.0] bin
    assert len(result.bins) == 1
    bin_ = result.bins[0]
    assert bin_.count == 2
    assert bin_.upper_inclusive is True
    assert bin_.lower_inclusive is True


def test_ece_weighted_average_matches_hand_computation():
    # Two bins: [0.0,0.1) with one perfectly-wrong-confidence point, [0.9,1.0]
    # with one perfectly-calibrated point.
    pairs = [CalibrationTarget(p=0.05, y=1), CalibrationTarget(p=0.95, y=1)]
    result = calibration_metrics.expected_calibration_error(pairs)
    # bin 0: mean_confidence=0.05, accuracy=1.0, gap=0.95, weight=0.5 -> 0.475
    # bin 9: mean_confidence=0.95, accuracy=1.0, gap=0.05, weight=0.5 -> 0.025
    assert result.ece == pytest.approx(0.5)


def test_ece_non_empty_bins_only_reported():
    result = calibration_metrics.expected_calibration_error([CalibrationTarget(p=0.05, y=1)])
    assert len(result.bins) == 1  # not 10 -- empty bins are omitted


# ---------------------------------------------------------------------------
# Confidence bands
# ---------------------------------------------------------------------------


def test_confidence_bands_empty_reports_zero_counts_not_errors():
    bands = calibration_metrics.confidence_bands([])
    assert all(b.count == 0 and b.mean_confidence is None for b in bands)


def test_confidence_bands_boundary_at_high_confidence_threshold():
    from evaluations.thresholds import HIGH_CONFIDENCE_THRESHOLD

    pairs = [CalibrationTarget(p=HIGH_CONFIDENCE_THRESHOLD, y=1)]
    bands = calibration_metrics.confidence_bands(pairs)
    high_band = next(b for b in bands if b.name == "high")
    medium_band = next(b for b in bands if b.name == "medium")
    assert high_band.count == 1  # falls into "high" (>= threshold), not "medium"
    assert medium_band.count == 0


def test_confidence_bands_boundary_at_1_0_is_in_high_band():
    pairs = [CalibrationTarget(p=1.0, y=1)]
    bands = calibration_metrics.confidence_bands(pairs)
    high_band = next(b for b in bands if b.name == "high")
    assert high_band.count == 1


# ---------------------------------------------------------------------------
# Selective accuracy
# ---------------------------------------------------------------------------


def test_selective_accuracy_fixed_cutoffs():
    pairs = [
        CalibrationTarget(p=0.95, y=1),
        CalibrationTarget(p=0.85, y=0),
        CalibrationTarget(p=0.55, y=1),
        CalibrationTarget(p=0.20, y=0),
    ]
    results = calibration_metrics.selective_accuracy(pairs)
    cutoffs = {r.cutoff: r for r in results}
    assert set(cutoffs) == {0.50, 0.60, 0.70, 0.80, 0.90}
    assert cutoffs[0.50].selected_count == 3
    assert cutoffs[0.50].correct_count == 2
    assert cutoffs[0.50].selected_accuracy == pytest.approx(2 / 3)
    assert cutoffs[0.50].coverage == pytest.approx(3 / 4)
    assert cutoffs[0.90].selected_count == 1
    assert cutoffs[0.90].selected_accuracy == 1.0


def test_selective_accuracy_empty_selection_reports_none_not_zero():
    pairs = [CalibrationTarget(p=0.1, y=1)]
    results = calibration_metrics.selective_accuracy(pairs)
    high_cutoff = next(r for r in results if r.cutoff == 0.90)
    assert high_cutoff.selected_count == 0
    assert high_cutoff.selected_accuracy is None


# ---------------------------------------------------------------------------
# Confidently wrong
# ---------------------------------------------------------------------------


def test_confidently_wrong_two_distinct_denominators():
    pairs = [
        CalibrationTarget(p=0.9, y=0),  # confidently wrong
        CalibrationTarget(p=0.85, y=1),  # high confidence, correct
        CalibrationTarget(p=0.3, y=0),  # wrong, but not high confidence
    ]
    result = calibration_metrics.confidently_wrong(pairs, threshold=0.8)
    assert result.confidently_wrong_among_scored["numerator"] == 1
    assert result.confidently_wrong_among_scored["denominator"] == 3
    assert result.wrong_among_high_confidence["numerator"] == 1
    assert result.wrong_among_high_confidence["denominator"] == 2


def test_confidently_wrong_empty_input_reports_none_rates():
    result = calibration_metrics.confidently_wrong([])
    assert result.confidently_wrong_among_scored["rate"] is None
    assert result.wrong_among_high_confidence["rate"] is None


# ---------------------------------------------------------------------------
# Overconfident failures ordering
# ---------------------------------------------------------------------------


def test_overconfident_failures_sorted_confidence_desc_then_incident_id_asc():
    records = [
        _record(incident_id="INC-003", deterministic_confidence=0.9, root_cause_correct=False, predicted_root_cause_label="wrong"),
        _record(incident_id="INC-001", deterministic_confidence=0.9, root_cause_correct=False, predicted_root_cause_label="wrong"),
        _record(incident_id="INC-002", deterministic_confidence=0.95, root_cause_correct=False, predicted_root_cause_label="wrong"),
        _record(incident_id="INC-004", deterministic_confidence=0.99, root_cause_correct=True),  # correct -- excluded
    ]
    failures = calibration_metrics.overconfident_failures(records)
    assert [f.incident_id for f in failures] == ["INC-002", "INC-001", "INC-003"]


def test_overconfident_failures_excludes_records_with_no_calibration_target():
    records = [
        _record(incident_id="INC-001", deterministic_confidence=None, root_cause_correct=False, predicted_root_cause_label="wrong"),
        _record(incident_id="INC-002", evaluation_errors=["provider_error"], deterministic_confidence=0.9, root_cause_correct=False, predicted_root_cause_label="wrong"),
    ]
    assert calibration_metrics.overconfident_failures(records) == []


def test_overconfident_failures_includes_unresolved_as_wrong():
    from evaluations.normalization import UNRESOLVED

    records = [_record(incident_id="INC-001", deterministic_confidence=0.7, root_cause_correct=False, predicted_root_cause_label=UNRESOLVED, root_cause_normalization_provenance=UNRESOLVED)]
    failures = calibration_metrics.overconfident_failures(records)
    assert len(failures) == 1
    assert failures[0].predicted_root_cause_label == UNRESOLVED
