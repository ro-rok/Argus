"""M7.2 correction pass, Fix 2 tests: typed metric-detail contracts.

Proves every metric payload persisted on `EvaluationRunSummary.metrics_detail`
is a validated Pydantic model -- a field-name typo, missing denominator,
invalid confidence range, or malformed ECE bin must fail validation before it
can reach an artifact. No live provider or infrastructure.
"""

import json

import pytest
from pydantic import ValidationError

from evaluations.engine import OFFLINE_FIXTURE_EVALUATOR_VERSION, evaluate_records
from evaluations.fixtures import ALL_FIXTURE_RECORDS, FIXTURE_RUN_ID
from evaluations.metric_schemas import (
    BreakdownMetric,
    ConfidenceBandMetric,
    ECEBinMetric,
    ECEMetric,
    EvaluationMetricsDetail,
    EvidenceRoundsMetric,
    LatencyMetric,
    RateMetric,
    RootCauseHitAt1Metric,
    SelectiveAccuracyMetric,
)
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
def evaluation_result():
    return evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)


@pytest.fixture(scope="module")
def metadata():
    from evaluations.artifacts import build_run_metadata

    return build_run_metadata(
        evaluation_run_id=FIXTURE_RUN_ID, timestamp="2026-07-06T00:00:00Z",
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION, dataset_version="fixture-v1",
        manifest_version="v1", corpus_identifier="fixture-corpus",
    )


# ---------------------------------------------------------------------------
# RateMetric
# ---------------------------------------------------------------------------


def test_rate_metric_valid():
    metric = RateMetric(numerator=3, denominator=5, rate=0.6)
    assert metric.rate == 0.6


def test_rate_metric_empty_population_has_none_rate():
    metric = RateMetric(numerator=0, denominator=0, rate=None)
    assert metric.rate is None


def test_rate_metric_rejects_rate_when_denominator_is_zero():
    with pytest.raises(ValidationError):
        RateMetric(numerator=0, denominator=0, rate=0.0)


def test_rate_metric_rejects_missing_rate_when_denominator_nonzero():
    with pytest.raises(ValidationError):
        RateMetric(numerator=1, denominator=2, rate=None)


def test_rate_metric_rejects_numerator_exceeding_denominator():
    with pytest.raises(ValidationError):
        RateMetric(numerator=5, denominator=2, rate=1.0)


def test_rate_metric_rejects_negative_numerator():
    with pytest.raises(ValidationError):
        RateMetric(numerator=-1, denominator=2, rate=0.0)


def test_rate_metric_rejects_out_of_range_rate():
    with pytest.raises(ValidationError):
        RateMetric(numerator=1, denominator=1, rate=1.5)


def test_rate_metric_missing_required_field_fails():
    with pytest.raises(ValidationError):
        RateMetric(numerator=1, denominator=2)  # missing 'rate'


def test_rate_metric_misspelled_field_is_ignored_or_fails():
    """Pydantic v2 default (ignore extra) means a misspelled field is simply
    absent from the model, and the required 'rate' field then fails -- either
    way, a typo like this cannot silently produce a valid metric."""
    with pytest.raises(ValidationError):
        RateMetric(numerator=1, denominator=2, rat=0.5)  # typo: 'rat' not 'rate'


# ---------------------------------------------------------------------------
# RootCauseHitAt1Metric
# ---------------------------------------------------------------------------


def test_root_cause_hit_at_1_metric_valid():
    metric = RootCauseHitAt1Metric(numerator=2, denominator=4, rate=0.5, unresolved_count=1)
    assert metric.unresolved_count == 1


def test_root_cause_hit_at_1_metric_rejects_unresolved_exceeding_denominator():
    with pytest.raises(ValidationError):
        RootCauseHitAt1Metric(numerator=0, denominator=2, rate=0.0, unresolved_count=5)


# ---------------------------------------------------------------------------
# EvidenceRoundsMetric / LatencyMetric -- empty-population consistency
# ---------------------------------------------------------------------------


def test_evidence_rounds_metric_valid_empty_population():
    metric = EvidenceRoundsMetric(average=None, median=None, maximum=None, count=0)
    assert metric.count == 0


def test_evidence_rounds_metric_rejects_partial_none_when_count_nonzero():
    with pytest.raises(ValidationError):
        EvidenceRoundsMetric(average=1.0, median=None, maximum=3, count=2)


def test_latency_metric_valid_empty_population():
    metric = LatencyMetric(p50_ms=None, p95_ms=None, count=0, policy="linear_interpolation_nearest_neighbors")
    assert metric.count == 0


def test_latency_metric_rejects_negative_latency():
    with pytest.raises(ValidationError):
        LatencyMetric(p50_ms=-1.0, p95_ms=10.0, count=2, policy="linear_interpolation_nearest_neighbors")


# ---------------------------------------------------------------------------
# ECE bins / bounds
# ---------------------------------------------------------------------------


def test_ece_bin_metric_valid():
    ECEBinMetric(
        lower_bound=0.1, upper_bound=0.2, lower_inclusive=True, upper_inclusive=False,
        count=3, mean_confidence=0.15, empirical_accuracy=0.5, calibration_gap=0.35, weighted_contribution=0.1,
    )


def test_ece_bin_metric_rejects_lower_bound_exceeding_upper_bound():
    with pytest.raises(ValidationError):
        ECEBinMetric(
            lower_bound=0.5, upper_bound=0.2, lower_inclusive=True, upper_inclusive=False,
            count=1, mean_confidence=0.3, empirical_accuracy=0.5, calibration_gap=0.2, weighted_contribution=0.1,
        )


def test_ece_bin_metric_rejects_out_of_range_bounds():
    with pytest.raises(ValidationError):
        ECEBinMetric(
            lower_bound=-0.1, upper_bound=0.2, lower_inclusive=True, upper_inclusive=False,
            count=1, mean_confidence=0.3, empirical_accuracy=0.5, calibration_gap=0.2, weighted_contribution=0.1,
        )


def test_ece_bin_metric_rejects_zero_count():
    """Empty bins are omitted from the report entirely -- a reported bin must
    have count > 0."""
    with pytest.raises(ValidationError):
        ECEBinMetric(
            lower_bound=0.1, upper_bound=0.2, lower_inclusive=True, upper_inclusive=False,
            count=0, mean_confidence=0.15, empirical_accuracy=0.5, calibration_gap=0.35, weighted_contribution=0.1,
        )


def test_ece_bin_metric_rejects_negative_weighted_contribution():
    with pytest.raises(ValidationError):
        ECEBinMetric(
            lower_bound=0.1, upper_bound=0.2, lower_inclusive=True, upper_inclusive=False,
            count=1, mean_confidence=0.15, empirical_accuracy=0.5, calibration_gap=0.35, weighted_contribution=-0.1,
        )


def test_ece_metric_empty_bins_requires_none_ece():
    metric = ECEMetric(ece=None, bins=[])
    assert metric.ece is None


def test_ece_metric_rejects_non_none_ece_with_no_bins():
    with pytest.raises(ValidationError):
        ECEMetric(ece=0.1, bins=[])


# ---------------------------------------------------------------------------
# Confidence bands
# ---------------------------------------------------------------------------


def test_confidence_band_metric_valid():
    ConfidenceBandMetric(
        name="high", lower_bound=0.8, upper_bound=1.0, lower_inclusive=True, upper_inclusive=True,
        count=2, mean_confidence=0.9, accuracy=0.5, confidence_gap=0.4,
    )


def test_confidence_band_metric_rejects_invalid_bounds():
    with pytest.raises(ValidationError):
        ConfidenceBandMetric(
            name="bad", lower_bound=0.9, upper_bound=0.5, lower_inclusive=True, upper_inclusive=True,
            count=1, mean_confidence=0.6, accuracy=0.5, confidence_gap=0.1,
        )


def test_confidence_band_metric_valid_empty_band():
    band = ConfidenceBandMetric(
        name="high", lower_bound=0.8, upper_bound=1.0, lower_inclusive=True, upper_inclusive=True,
        count=0, mean_confidence=None, accuracy=None, confidence_gap=None,
    )
    assert band.count == 0


def test_confidence_band_metric_rejects_partial_none_when_count_nonzero():
    with pytest.raises(ValidationError):
        ConfidenceBandMetric(
            name="high", lower_bound=0.8, upper_bound=1.0, lower_inclusive=True, upper_inclusive=True,
            count=1, mean_confidence=None, accuracy=0.5, confidence_gap=0.1,
        )


# ---------------------------------------------------------------------------
# Selective accuracy
# ---------------------------------------------------------------------------


def test_selective_accuracy_metric_valid():
    SelectiveAccuracyMetric(cutoff=0.5, selected_count=4, coverage=0.4, selected_accuracy=0.75, correct_count=3)


def test_selective_accuracy_metric_rejects_correct_exceeding_selected():
    with pytest.raises(ValidationError):
        SelectiveAccuracyMetric(cutoff=0.5, selected_count=2, coverage=0.4, selected_accuracy=1.0, correct_count=5)


def test_selective_accuracy_metric_valid_zero_selected():
    metric = SelectiveAccuracyMetric(cutoff=0.9, selected_count=0, coverage=0.0, selected_accuracy=None, correct_count=0)
    assert metric.selected_accuracy is None


# ---------------------------------------------------------------------------
# Breakdown
# ---------------------------------------------------------------------------


def test_breakdown_metric_valid():
    BreakdownMetric(incident_count=3, correct_count=2, accuracy=2 / 3)


def test_breakdown_metric_rejects_correct_exceeding_incident_count():
    with pytest.raises(ValidationError):
        BreakdownMetric(incident_count=2, correct_count=5, accuracy=1.0)


def test_breakdown_metric_valid_zero_incidents():
    metric = BreakdownMetric(incident_count=0, correct_count=0, accuracy=None)
    assert metric.accuracy is None


# ---------------------------------------------------------------------------
# EvaluationMetricsDetail integration -- built from the real engine
# ---------------------------------------------------------------------------


def test_complete_metrics_detail_validates(evaluation_result):
    assert isinstance(evaluation_result.summary.metrics_detail, EvaluationMetricsDetail)


def test_missing_required_metric_field_fails():
    with pytest.raises(ValidationError):
        EvaluationMetricsDetail()  # every field is required


def test_engine_output_is_fully_typed(evaluation_result):
    detail = evaluation_result.summary.metrics_detail
    assert isinstance(detail.root_cause_hit_at_1, RootCauseHitAt1Metric)
    assert all(isinstance(b, ECEBinMetric) for b in detail.expected_calibration_error.bins)
    assert all(isinstance(b, ConfidenceBandMetric) for b in detail.confidence_bands)
    assert all(isinstance(s, SelectiveAccuracyMetric) for s in detail.selective_accuracy)
    assert all(hasattr(f, "incident_id") for f in detail.overconfident_failures)
    assert all(isinstance(v, BreakdownMetric) for v in evaluation_result.summary.service_breakdown.values())


def test_json_round_trip_preserves_typed_metric_detail_exactly(evaluation_result):
    dumped = evaluation_result.summary.model_dump(mode="json")
    serialized = json.dumps(dumped)
    reloaded_dict = json.loads(serialized)
    reloaded_summary = EvaluationRunSummary(**reloaded_dict)
    assert reloaded_summary.metrics_detail == evaluation_result.summary.metrics_detail
    assert reloaded_summary.model_dump(mode="json") == dumped


def test_report_rendering_works_from_typed_metrics(evaluation_result):
    from evaluations.artifacts import build_run_metadata
    from evaluations.report import render_report

    metadata = build_run_metadata(
        evaluation_run_id=FIXTURE_RUN_ID, timestamp="2026-07-06T00:00:00Z",
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION, dataset_version="fixture-v1",
        manifest_version="v1", corpus_identifier="fixture-corpus",
    )
    report = render_report(evaluation_result.summary, metadata, evaluation_result.scored_records)
    assert "# Argus M7 Evaluation Report" in report


def test_artifact_writer_rejects_malformed_metrics_detail_before_staging_commit(tmp_path, evaluation_result):
    from evaluations.artifacts import EvaluationRunValidationError, build_run_metadata, write_evaluation_run

    metadata = build_run_metadata(
        evaluation_run_id=FIXTURE_RUN_ID, timestamp="2026-07-06T00:00:00Z",
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION, dataset_version="fixture-v1",
        manifest_version="v1", corpus_identifier="fixture-corpus",
    )
    # A summary whose metrics_detail-derived incident_count disagrees with the
    # records list is exactly the malformed-artifact scenario Fix 2 exists to
    # catch before persistence.
    malformed_summary = evaluation_result.summary.model_copy(update={"scored_incident_count": 999})
    with pytest.raises(EvaluationRunValidationError):
        write_evaluation_run(
            tmp_path, records=evaluation_result.scored_records, summary=malformed_summary,
            metadata=metadata, report_markdown="# report",
        )
    assert list(tmp_path.iterdir()) == []


# ---------------------------------------------------------------------------
# M7.2 final correction pass, Fix 2: unknown fields forbidden everywhere
# ---------------------------------------------------------------------------


def test_strict_evaluation_model_is_the_shared_base():
    from evaluations.metric_schemas import StrictEvaluationModel

    for model in (RateMetric, ECEBinMetric, ConfidenceBandMetric, EvaluationMetricsDetail, BreakdownMetric):
        assert issubclass(model, StrictEvaluationModel)


def test_rate_metric_rejects_a_valid_rate_plus_a_typo():
    with pytest.raises(ValidationError, match="raet"):
        RateMetric(numerator=1, denominator=2, rate=0.5, raet=0.7)


def test_ece_bin_metric_rejects_one_extra_field():
    with pytest.raises(ValidationError, match="unexpected_field"):
        ECEBinMetric(
            lower_bound=0.1, upper_bound=0.2, lower_inclusive=True, upper_inclusive=False,
            count=1, mean_confidence=0.15, empirical_accuracy=1.0, calibration_gap=0.85,
            weighted_contribution=0.1, unexpected_field="bad",
        )


def test_confidence_band_metric_rejects_one_extra_field():
    with pytest.raises(ValidationError, match="typo_field"):
        ConfidenceBandMetric(
            name="high", lower_bound=0.8, upper_bound=1.0, lower_inclusive=True, upper_inclusive=True,
            count=1, mean_confidence=0.9, accuracy=1.0, confidence_gap=0.1, typo_field=1,
        )


def _valid_metrics_detail_kwargs() -> dict:
    return dict(
        root_cause_hit_at_1=dict(numerator=1, denominator=2, rate=0.5, unresolved_count=0),
        category_hit_at_1=dict(numerator=1, denominator=2, rate=0.5),
        retrieval_hit_at_2=dict(numerator=1, denominator=1, rate=1.0, per_incident={"INC-001": True}),
        evidence_sufficiency=dict(numerator=1, denominator=2, rate=0.5),
        escalation=dict(numerator=0, denominator=2, rate=0.0),
        tool_success=dict(successful_count=1, failure_count=0, denominator=1, rate=1.0),
        evidence_rounds=dict(average=1.0, median=1.0, maximum=1, count=2),
        latency=dict(p50_ms=100.0, p95_ms=200.0, count=2, policy="linear_interpolation_nearest_neighbors"),
        confidence_contract_violations=[],
        brier_score=0.1,
        expected_calibration_error=dict(ece=None, bins=[]),
        confidence_bands=[],
        selective_accuracy=[],
        confidently_wrong=dict(
            threshold=0.8,
            confidently_wrong_among_scored=dict(numerator=0, denominator=2, rate=0.0),
            wrong_among_high_confidence=dict(numerator=0, denominator=0, rate=None),
        ),
        overconfident_failures=[],
        failure_taxonomy=dict(counts={}, by_incident={}, restricted={}),
        evidence_reference_validity_rule="rule text",
        supported_contradicted_violations=[],
        missing_evidence_summary=dict(total_missing_evidence_count=0, incidents_with_missing_evidence=[], missing_evidence_descriptions="not_available"),
        service_breakdown={},
        category_breakdown=None,
    )


def test_evaluation_metrics_detail_rejects_unknown_top_level_metric():
    kwargs = _valid_metrics_detail_kwargs()
    kwargs["unexpected_metric"] = 123
    with pytest.raises(ValidationError, match="unexpected_metric"):
        EvaluationMetricsDetail(**kwargs)


def test_evaluation_metrics_detail_rejects_unknown_field_nested_in_a_metric_dict():
    kwargs = _valid_metrics_detail_kwargs()
    kwargs["root_cause_hit_at_1"] = {**kwargs["root_cause_hit_at_1"], "extra_field": "bad"}
    with pytest.raises(ValidationError, match="extra_field"):
        EvaluationMetricsDetail(**kwargs)


def test_evaluation_metrics_detail_valid_kwargs_construct_successfully():
    EvaluationMetricsDetail(**_valid_metrics_detail_kwargs())  # must not raise


def test_incident_evaluation_record_rejects_unknown_field():
    from evaluations.schemas import IncidentEvaluationRecord

    with pytest.raises(ValidationError, match="unknown_field"):
        IncidentEvaluationRecord(
            evaluator_version="v1", evaluation_run_id="run-1", incident_id="INC-001",
            service="checkout-service", expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
            predicted_root_cause_label="checkout_promo_code_null_pointer_deploy",
            root_cause_normalization_provenance="deterministic_keyword",
            decision_status="no_action_reported", unknown_field="bad",
        )


def test_evaluation_run_summary_rejects_unknown_field():
    with pytest.raises(ValidationError, match="unknown_field"):
        EvaluationRunSummary(
            evaluator_version="v1", evaluation_run_id="run-1", timestamp="2026-07-06T00:00:00Z",
            dataset_version="v1", corpus_identifier="c1", incident_count=0, unknown_field="bad",
        )


def test_run_metadata_rejects_unknown_field():
    from evaluations.artifacts import RunMetadata

    with pytest.raises(ValidationError, match="unknown_field"):
        RunMetadata(
            evaluation_run_id="run-1", timestamp="2026-07-06T00:00:00Z", evaluator_version="v1",
            dataset_version="v1", manifest_version="v1", corpus_identifier="c1",
            git_commit_sha="not_available", model_provider_identifier="not_available",
            retrieval_index_names={}, confidence_policy_identifier="p1", unknown_field="bad",
        )


def test_staged_record_with_unknown_field_fails_validation(tmp_path, evaluation_result, metadata):
    from evaluations.artifacts import EvaluationRunValidationError, validate_staged_run_directory

    staging_dir = tmp_path / "staging"
    staging_dir.mkdir()
    records_payload = [r.model_dump(mode="json") for r in evaluation_result.scored_records]
    records_payload[0]["unknown_field"] = "bad"
    (staging_dir / "records.json").write_text(json.dumps(records_payload), encoding="utf-8")
    (staging_dir / "summary.json").write_text(
        json.dumps({"metadata": metadata.model_dump(mode="json"), "summary": evaluation_result.summary.model_dump(mode="json")}),
        encoding="utf-8",
    )
    (staging_dir / "report.md").write_text("# report\n\ncontent", encoding="utf-8")
    with pytest.raises(EvaluationRunValidationError, match="unknown_field"):
        validate_staged_run_directory(
            staging_dir, expected_run_id=FIXTURE_RUN_ID, expected_evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION
        )


def test_staged_summary_with_unknown_field_fails_validation(tmp_path, evaluation_result, metadata):
    from evaluations.artifacts import EvaluationRunValidationError, validate_staged_run_directory

    staging_dir = tmp_path / "staging"
    staging_dir.mkdir()
    (staging_dir / "records.json").write_text(
        json.dumps([r.model_dump(mode="json") for r in evaluation_result.scored_records]), encoding="utf-8"
    )
    summary_payload = evaluation_result.summary.model_dump(mode="json")
    summary_payload["unknown_field"] = "bad"
    (staging_dir / "summary.json").write_text(
        json.dumps({"metadata": metadata.model_dump(mode="json"), "summary": summary_payload}), encoding="utf-8"
    )
    (staging_dir / "report.md").write_text("# report\n\ncontent", encoding="utf-8")
    with pytest.raises(EvaluationRunValidationError, match="unknown_field"):
        validate_staged_run_directory(
            staging_dir, expected_run_id=FIXTURE_RUN_ID, expected_evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION
        )


def test_staged_metadata_with_unknown_field_fails_validation(tmp_path, evaluation_result, metadata):
    from evaluations.artifacts import EvaluationRunValidationError, validate_staged_run_directory

    staging_dir = tmp_path / "staging"
    staging_dir.mkdir()
    (staging_dir / "records.json").write_text(
        json.dumps([r.model_dump(mode="json") for r in evaluation_result.scored_records]), encoding="utf-8"
    )
    metadata_payload = metadata.model_dump(mode="json")
    metadata_payload["unknown_field"] = "bad"
    (staging_dir / "summary.json").write_text(
        json.dumps({"metadata": metadata_payload, "summary": evaluation_result.summary.model_dump(mode="json")}), encoding="utf-8"
    )
    (staging_dir / "report.md").write_text("# report\n\ncontent", encoding="utf-8")
    with pytest.raises(EvaluationRunValidationError, match="unknown_field"):
        validate_staged_run_directory(
            staging_dir, expected_run_id=FIXTURE_RUN_ID, expected_evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION
        )


def test_valid_existing_fixtures_still_validate_unchanged():
    """The strict extra='forbid' migration must not break any of the 15
    frozen synthetic fixtures -- they were already exhaustively field-complete."""
    from evaluations.fixtures import ALL_FIXTURE_RECORDS as records

    for record in records:
        # Round-tripping through dump+reconstruction re-validates with the
        # now-strict model and must not raise.
        record.__class__(**record.model_dump(mode="python"))
