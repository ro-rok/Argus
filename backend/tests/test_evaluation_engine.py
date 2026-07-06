"""M7.2 engine integration tests: `evaluations.engine.evaluate_records` against
the frozen fixture suite (`evaluations.fixtures`), plus the M7.2 correction
pass Fix 3 run-mode/baseline-identity invariants. No live provider or
infrastructure; this exercises the wiring between every metric module, not
just each module in isolation.
"""

import pytest

from evaluations.engine import (
    OFFLINE_FIXTURE_EVALUATOR_VERSION,
    RunModeViolationError,
    evaluate_records,
)
from evaluations.fixtures import ALL_FIXTURE_RECORDS, FIXTURE_RUN_ID
from evaluations.schemas import NOT_ASSESSABLE, RESERVED_BASELINE_EVALUATOR_VERSION

RUN_KWARGS = dict(
    evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION,
    evaluation_run_id=FIXTURE_RUN_ID,
    dataset_version="fixture-v1",
    corpus_identifier="fixture-corpus",
    timestamp="2026-07-06T00:00:00Z",
    run_mode="offline_fixture",
)


def test_evaluator_version_is_never_the_reserved_live_baseline_sentinel():
    assert OFFLINE_FIXTURE_EVALUATOR_VERSION != RESERVED_BASELINE_EVALUATOR_VERSION


def test_evaluate_records_runs_over_the_frozen_fixture_suite():
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    assert result.summary.incident_count == len(ALL_FIXTURE_RECORDS)
    assert result.summary.evaluator_version == OFFLINE_FIXTURE_EVALUATOR_VERSION
    assert result.summary.is_baseline is False
    assert result.summary.baseline_locked is False


def test_scored_incident_count_excludes_only_the_fatal_error_fixture():
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    # exactly one fixture (FIXTURE-PROVIDER-FAILURE) has a non-empty evaluation_errors
    assert result.summary.evaluation_error_count == 1
    assert result.summary.scored_incident_count == len(ALL_FIXTURE_RECORDS) - 1


def test_root_cause_hit_at_1_matches_hand_count():
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    scored = [r for r in ALL_FIXTURE_RECORDS if not r.evaluation_errors]
    expected_correct = sum(1 for r in scored if r.root_cause_correct is True)
    detail = result.metrics_detail.root_cause_hit_at_1
    assert detail.numerator == expected_correct
    assert detail.denominator == len(scored)
    assert result.summary.root_cause_hit_at_1 == expected_correct / len(scored)


def test_metrics_detail_is_a_fully_typed_model_embedded_on_the_summary():
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    assert result.summary.metrics_detail is not None
    assert result.summary.metrics_detail is result.metrics_detail
    assert result.metrics_detail.expected_calibration_error is not None
    assert isinstance(result.metrics_detail.overconfident_failures, list)
    assert result.metrics_detail.failure_taxonomy is not None


def test_evidence_reference_validity_and_numeric_provenance_are_not_assessable():
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    assert result.summary.evidence_reference_validity == NOT_ASSESSABLE
    assert result.summary.numeric_provenance_completeness == NOT_ASSESSABLE


def test_computed_records_carry_populated_failure_categories():
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    by_id = {r.incident_id: r for r in result.scored_records}
    assert "prediction_unresolved" in by_id["FIXTURE-UNRESOLVED-NORMALIZATION"].failure_categories
    assert "tool_execution_failure" in by_id["FIXTURE-TOOL-FAILURE"].failure_categories
    assert "evaluation_failure" in by_id["FIXTURE-PROVIDER-FAILURE"].failure_categories
    assert "provider_failure" in by_id["FIXTURE-PROVIDER-FAILURE"].failure_categories


def test_fatal_fixture_record_never_receives_prediction_quality_categories():
    """M7.2 correction pass, Fix 4, exercised through the full engine wiring."""
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    by_id = {r.incident_id: r for r in result.scored_records}
    fatal_categories = by_id["FIXTURE-PROVIDER-FAILURE"].failure_categories
    assert "prediction_unresolved" not in fatal_categories
    assert "wrong_root_cause" not in fatal_categories
    assert "confidently_wrong" not in fatal_categories
    assert "unsupported_hypothesis" not in fatal_categories


def test_engine_stamps_run_identity_onto_every_record():
    """So that artifacts.write_evaluation_run()'s cross-file identity check is
    a meaningful guarantee rather than a footgun every caller must satisfy by
    hand (see engine._finalize_records)."""
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    for record in result.scored_records:
        assert record.evaluation_run_id == FIXTURE_RUN_ID
        assert record.evaluator_version == OFFLINE_FIXTURE_EVALUATOR_VERSION


def test_service_and_category_breakdown_present_for_multiple_real_values():
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    assert len(result.summary.service_breakdown) >= 5
    assert result.summary.category_breakdown is not None
    assert len(result.summary.category_breakdown) >= 3


def test_evaluate_records_is_deterministic_given_the_same_input():
    result_a = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    result_b = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    assert result_a.summary.model_dump() == result_b.summary.model_dump()


def test_evaluate_records_empty_input_does_not_crash():
    result = evaluate_records([], **RUN_KWARGS)
    assert result.summary.incident_count == 0
    assert result.summary.scored_incident_count == 0
    assert result.summary.root_cause_hit_at_1 is None
    assert result.summary.brier_score is None


# ---------------------------------------------------------------------------
# M7.2 correction pass, Fix 3: run-mode / baseline identity
# ---------------------------------------------------------------------------


def test_offline_fixture_mode_produces_non_baseline_unlocked_summary():
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    assert result.summary.is_baseline is False
    assert result.summary.baseline_locked is False


def test_offline_fixture_mode_rejects_the_reserved_baseline_version():
    kwargs = {**RUN_KWARGS, "evaluator_version": RESERVED_BASELINE_EVALUATOR_VERSION}
    with pytest.raises(RunModeViolationError):
        evaluate_records(ALL_FIXTURE_RECORDS, **kwargs)


def test_live_baseline_mode_requires_the_reserved_evaluator_version():
    kwargs = {**RUN_KWARGS, "evaluator_version": OFFLINE_FIXTURE_EVALUATOR_VERSION, "run_mode": "live_baseline"}
    with pytest.raises(RunModeViolationError):
        evaluate_records(ALL_FIXTURE_RECORDS, **kwargs)


def test_live_baseline_mode_with_reserved_version_produces_baseline_true_but_unlocked():
    kwargs = {**RUN_KWARGS, "evaluator_version": RESERVED_BASELINE_EVALUATOR_VERSION, "run_mode": "live_baseline"}
    result = evaluate_records(ALL_FIXTURE_RECORDS, **kwargs)
    assert result.summary.is_baseline is True
    # Locking is deferred to artifacts.finalize_and_write_evaluation_run() --
    # evaluate_records() itself must never claim locked=True.
    assert result.summary.baseline_locked is False


def test_live_nonbaseline_mode_cannot_use_the_reserved_baseline_version():
    kwargs = {**RUN_KWARGS, "evaluator_version": RESERVED_BASELINE_EVALUATOR_VERSION, "run_mode": "live_nonbaseline"}
    with pytest.raises(RunModeViolationError):
        evaluate_records(ALL_FIXTURE_RECORDS, **kwargs)


def test_live_nonbaseline_mode_produces_non_baseline_unlocked_summary():
    kwargs = {**RUN_KWARGS, "evaluator_version": "some-other-live-evaluator-v1", "run_mode": "live_nonbaseline"}
    result = evaluate_records(ALL_FIXTURE_RECORDS, **kwargs)
    assert result.summary.is_baseline is False
    assert result.summary.baseline_locked is False
