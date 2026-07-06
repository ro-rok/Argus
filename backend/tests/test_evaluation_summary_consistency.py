"""M7.2 final correction pass, Fix 3 tests: `EvaluationRunSummary`'s
`model_validator(mode="after")` enforcing that every summary field duplicating
a `metrics_detail` value is exactly consistent with it (small float
tolerance), and that the incident/scored/error count arithmetic always holds.

Uses the real engine output (`evaluations.fixtures` + `evaluations.engine`) as
a known-valid baseline, then mutates one duplicated field at a time via
`model_dump()` + `model_validate()` (which forces the validator to re-run,
unlike `model_copy(update=...)`, which does not validate) to prove each
mismatch fails closed. No live provider or infrastructure.
"""

import json

import pytest
from pydantic import ValidationError

from evaluations.engine import OFFLINE_FIXTURE_EVALUATOR_VERSION, evaluate_records
from evaluations.fixtures import ALL_FIXTURE_RECORDS, FIXTURE_RUN_ID
from evaluations.schemas import EvaluationRunSummary

RUN_KWARGS = dict(
    evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION,
    evaluation_run_id=FIXTURE_RUN_ID,
    dataset_version="fixture-v1",
    corpus_identifier="fixture-corpus",
    timestamp="2026-07-06T00:00:00Z",
    run_mode="offline_fixture",
)


@pytest.fixture(scope="module")
def valid_summary() -> EvaluationRunSummary:
    return evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS).summary


def _mutate_and_revalidate(summary: EvaluationRunSummary, **overrides) -> EvaluationRunSummary:
    """`model_copy(update=...)` does not re-run validators -- reconstructing
    via `model_dump()` + `model_validate()` forces the consistency validator
    to actually execute against the mutated value."""
    data = summary.model_dump(mode="python")
    data.update(overrides)
    return EvaluationRunSummary.model_validate(data)


def test_valid_engine_output_still_validates(valid_summary):
    # Sanity: the fixture itself already round-tripped through the real
    # validator once during evaluate_records(); prove it survives a second,
    # explicit round-trip too.
    _mutate_and_revalidate(valid_summary)


@pytest.mark.parametrize("field_name,bad_value", [
    ("root_cause_hit_at_1", 0.010101),
    ("category_hit_at_1", 0.020202),
    ("retrieval_hit_at_2", 0.030303),
    ("evidence_sufficiency_rate", 0.040404),
    ("escalation_rate", 0.050505),
    ("tool_success_rate", 0.060606),
    ("average_evidence_rounds", 99.0),
    ("median_evidence_rounds", 98.0),
    ("maximum_evidence_rounds", 97),
    ("p50_latency_ms", 123456.0),
    ("p95_latency_ms", 654321.0),
    ("brier_score", 0.999999),
    ("expected_calibration_error", 0.888888),
    ("confidently_wrong_rate", 0.111111),
    ("high_confidence_error_rate", 0.222222),
])
def test_mismatched_duplicated_scalar_field_fails(valid_summary, field_name, bad_value):
    with pytest.raises(ValidationError, match=field_name):
        _mutate_and_revalidate(valid_summary, **{field_name: bad_value})


def test_mismatched_failure_taxonomy_counts_fails(valid_summary):
    tampered = dict(valid_summary.failure_category_counts)
    tampered["a_category_that_does_not_exist"] = 999
    with pytest.raises(ValidationError, match="failure_category_counts"):
        _mutate_and_revalidate(valid_summary, failure_category_counts=tampered)


def test_mismatched_service_breakdown_fails(valid_summary):
    with pytest.raises(ValidationError, match="service_breakdown"):
        _mutate_and_revalidate(valid_summary, service_breakdown={})


def test_mismatched_category_breakdown_fails(valid_summary):
    with pytest.raises(ValidationError, match="category_breakdown"):
        _mutate_and_revalidate(valid_summary, category_breakdown={})


def test_inconsistent_incident_scored_error_counts_fails(valid_summary):
    with pytest.raises(ValidationError, match="scored_incident_count"):
        _mutate_and_revalidate(valid_summary, scored_incident_count=valid_summary.scored_incident_count + 1)


def test_root_cause_denominator_must_equal_scored_incident_count(valid_summary):
    """metrics_detail.root_cause_hit_at_1.denominator == scored_incident_count
    is enforced; category/retrieval denominators are eligibility-dependent and
    deliberately NOT constrained to equal it."""
    with pytest.raises(ValidationError, match="root_cause_hit_at_1.denominator"):
        _mutate_and_revalidate(valid_summary, scored_incident_count=valid_summary.scored_incident_count - 1, evaluation_error_count=valid_summary.evaluation_error_count + 1)


def test_none_versus_numeric_mismatch_fails(valid_summary):
    """A None top-level field paired with a real metrics_detail value (or the
    reverse) must never be treated as equal."""
    assert valid_summary.brier_score is not None  # sanity: fixture run has real calibration data
    with pytest.raises(ValidationError, match="brier_score"):
        _mutate_and_revalidate(valid_summary, brier_score=None)


def test_none_versus_none_is_consistent():
    """Both sides None is a legitimate match, not a mismatch."""
    empty_result = evaluate_records([], **{**RUN_KWARGS, "evaluation_run_id": "empty-run"})
    assert empty_result.summary.root_cause_hit_at_1 is None
    assert empty_result.summary.metrics_detail.root_cause_hit_at_1.rate is None
    _mutate_and_revalidate(empty_result.summary)  # must not raise


def test_floating_point_values_within_tolerance_pass(valid_summary):
    """A value that differs only by less than the documented 1e-12 tolerance
    must still validate -- this is not a bug, it is the documented tolerance."""
    nudged = valid_summary.root_cause_hit_at_1 + 1e-13
    _mutate_and_revalidate(valid_summary, root_cause_hit_at_1=nudged)  # must not raise


def test_floating_point_values_outside_tolerance_fail(valid_summary):
    nudged = valid_summary.root_cause_hit_at_1 + 1e-6
    with pytest.raises(ValidationError, match="root_cause_hit_at_1"):
        _mutate_and_revalidate(valid_summary, root_cause_hit_at_1=nudged)


def test_metrics_detail_none_skips_consistency_checks_entirely():
    """metrics_detail is optional -- a summary with it absent must still
    validate on the strength of the count-arithmetic check alone."""
    EvaluationRunSummary(
        evaluator_version="v1", evaluation_run_id="run-1", timestamp="2026-07-06T00:00:00Z",
        dataset_version="v1", corpus_identifier="c1", incident_count=5,
        scored_incident_count=4, evaluation_error_count=1,
    )


def test_staged_artifact_validation_rejects_a_corrupted_duplicated_metric(tmp_path, valid_summary):
    """A hand-corrupted summary.json where a top-level rate disagrees with its
    metrics_detail source must fail during EvaluationRunSummary re-parsing
    inside validate_staged_run_directory() -- the same fail-closed path any
    other malformed summary hits."""
    from evaluations.artifacts import (
        EvaluationRunValidationError,
        build_run_metadata,
        validate_staged_run_directory,
    )
    from evaluations.fixtures import ALL_FIXTURE_RECORDS as records

    metadata = build_run_metadata(
        evaluation_run_id=FIXTURE_RUN_ID, timestamp="2026-07-06T00:00:00Z",
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION, dataset_version="fixture-v1",
        manifest_version="v1", corpus_identifier="fixture-corpus",
    )
    result = evaluate_records(records, **RUN_KWARGS)

    staging_dir = tmp_path / "staging"
    staging_dir.mkdir()
    (staging_dir / "records.json").write_text(
        json.dumps([r.model_dump(mode="json") for r in result.scored_records]), encoding="utf-8"
    )
    summary_payload = result.summary.model_dump(mode="json")
    summary_payload["brier_score"] = (summary_payload["brier_score"] or 0.0) + 0.5  # disagree with metrics_detail
    (staging_dir / "summary.json").write_text(
        json.dumps({"metadata": metadata.model_dump(mode="json"), "summary": summary_payload}), encoding="utf-8"
    )
    (staging_dir / "report.md").write_text("# report\n\ncontent", encoding="utf-8")

    with pytest.raises(EvaluationRunValidationError, match="EvaluationRunSummary validation"):
        validate_staged_run_directory(
            staging_dir, expected_run_id=FIXTURE_RUN_ID, expected_evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION
        )


def test_report_rendering_can_never_see_a_disagreeing_summary(valid_summary):
    """render_report() is never responsible for detecting inconsistencies --
    a mismatched summary simply cannot be constructed, so there is nothing
    for the renderer to receive."""
    with pytest.raises(ValidationError):
        _mutate_and_revalidate(valid_summary, root_cause_hit_at_1=0.0101)
    # If construction had succeeded, only then would render_report(...) be
    # callable -- it never gets that far.
