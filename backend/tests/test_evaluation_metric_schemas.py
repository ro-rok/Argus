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
