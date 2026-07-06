"""Fix 2: calibration denominator correction tests.

Proves unresolved and ambiguous root-cause predictions contribute y=0 to
calibration rather than being silently excluded, and that only fatal
evaluation/no-confidence records are excluded. No live provider or infrastructure.
"""

from evaluations.calibration import calibration_target
from evaluations.normalization import UNRESOLVED
from evaluations.schemas import IncidentEvaluationRecord


def _record(**overrides) -> IncidentEvaluationRecord:
    base = dict(
        evaluator_version="ARGUS_E2E_BASELINE_V1",
        evaluation_run_id="run-0001",
        incident_id="INC-001",
        service="checkout-service",
        expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
        predicted_root_cause_label="checkout_promo_code_null_pointer_deploy",
        root_cause_normalization_provenance="deterministic_alias",
        root_cause_correct=True,
        decision_status="no_action_reported",
        deterministic_confidence=0.5,
    )
    base.update(overrides)
    return IncidentEvaluationRecord(**base)


def test_correct_resolved_prediction_contributes_y_1():
    record = _record(deterministic_confidence=0.7, root_cause_correct=True)
    target = calibration_target(record)
    assert target is not None
    assert target.p == 0.7
    assert target.y == 1


def test_wrong_resolved_prediction_contributes_y_0():
    record = _record(deterministic_confidence=0.6, root_cause_correct=False, predicted_root_cause_label="unrelated_label")
    target = calibration_target(record)
    assert target is not None
    assert target.p == 0.6
    assert target.y == 0


def test_unresolved_prediction_with_high_confidence_contributes_y_0_not_excluded():
    """The exact defect this fix corrects: an unresolved prediction with a high
    stated confidence must count against calibration, not be dropped from the
    denominator."""
    record = _record(
        deterministic_confidence=0.90,
        root_cause_normalization_provenance=UNRESOLVED,
        predicted_root_cause_label=UNRESOLVED,
        root_cause_correct=False,
    )
    target = calibration_target(record)
    assert target is not None
    assert target.p == 0.90
    assert target.y == 0


def test_ambiguous_prediction_with_confidence_contributes_y_0():
    """Ambiguous normalization shares the `unresolved` provenance sentinel (see
    evaluations.normalization) -- it must be treated identically to a true
    zero-match unresolved prediction for calibration purposes."""
    record = _record(
        deterministic_confidence=0.80,
        root_cause_normalization_provenance=UNRESOLVED,
        root_cause_normalization_candidates=["label_a", "label_b"],
        predicted_root_cause_label=UNRESOLVED,
        root_cause_correct=False,
    )
    target = calibration_target(record)
    assert target is not None
    assert target.p == 0.80
    assert target.y == 0


def test_fatal_evaluation_error_is_excluded_from_calibration():
    record = _record(deterministic_confidence=0.9, evaluation_errors=["graph_invocation_failed"])
    assert calibration_target(record) is None


def test_missing_confidence_is_excluded_from_calibration():
    record = _record(deterministic_confidence=None)
    assert calibration_target(record) is None


def test_out_of_range_confidence_is_excluded_from_calibration():
    record = _record(deterministic_confidence=1.5)
    assert calibration_target(record) is None


def test_unresolved_without_fatal_error_is_not_excluded():
    """Unresolved normalization alone -- with no evaluation_errors entry -- must
    NOT trigger exclusion; only a genuine fatal failure or missing confidence may."""
    record = _record(
        deterministic_confidence=0.4,
        root_cause_normalization_provenance=UNRESOLVED,
        predicted_root_cause_label=UNRESOLVED,
        root_cause_correct=False,
        evaluation_errors=[],
    )
    assert calibration_target(record) is not None
