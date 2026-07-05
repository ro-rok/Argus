from app.domain.metrics import MetricObservation, ThresholdCandidate, check_compatibility, to_canonical
from app.domain.recovery import build_metric_observation, evaluate_recovery


def test_to_canonical_converts_ratio_to_percent():
    result = to_canonical("error_rate", "ratio", 0.12)
    assert result == ("percent", 12.0)


def test_to_canonical_returns_none_for_unknown_unit():
    assert to_canonical("error_rate", "furlongs", 1.0) is None


def test_to_canonical_returns_none_for_unknown_semantic():
    assert to_canonical(None, "%", 1.0) is None


def test_check_compatibility_rejects_semantic_mismatch():
    observation = MetricObservation(metric_name="latency", metric_semantic="latency", value=323, unit="ms", service="checkout-service", source_tool="query_metrics")
    threshold = ThresholdCandidate(value=0.3, unit="%", metric_semantic="error_rate", source="incident_context")

    result = check_compatibility(observation, threshold)

    assert result.compatible is False
    assert result.reason == "metric_semantic_mismatch"


def test_check_compatibility_rejects_unit_mismatch_within_same_semantic():
    observation = MetricObservation(metric_name="latency", metric_semantic="latency", value=1.2, unit="furlongs", service="checkout-service", source_tool="query_metrics")
    threshold = ThresholdCandidate(value=500, unit="ms", metric_semantic="latency", source="runbook")

    result = check_compatibility(observation, threshold)

    assert result.compatible is False
    assert result.reason == "unit_mismatch"


def test_check_compatibility_accepts_matching_semantic_and_convertible_unit():
    observation = MetricObservation(metric_name="5xx_error_rate", metric_semantic="error_rate", value=7.22, unit="%", service="checkout-service", source_tool="query_metrics")
    threshold = ThresholdCandidate(value=0.3, unit="%", metric_semantic="error_rate", source="incident_context")

    result = check_compatibility(observation, threshold)

    assert result.compatible is True
    assert result.observed_canonical_unit == "percent"
    assert result.observed_canonical_value == 7.22
    assert result.threshold_canonical_value == 0.3


def test_build_metric_observation_from_query_metrics_result():
    result = {"service": "checkout-service", "metric": "5xx_error_rate", "metric_semantic": "error_rate", "current": 12.0, "unit": "%"}
    observation = build_metric_observation("query_metrics", {"service": "checkout-service", "metric": "5xx_error_rate"}, result)

    assert observation.metric_semantic == "error_rate"
    assert observation.value == 12.0
    assert observation.unit == "%"


def test_build_metric_observation_from_search_logs_result():
    result = {"service": "cart-service", "match_count": 3}
    observation = build_metric_observation("search_logs", {"service": "cart-service", "query": "redis pool"}, result)

    assert observation.metric_semantic == "error_count"
    assert observation.value == 3
    assert observation.unit == "count"


def test_evaluate_recovery_rejects_incompatible_post_observation_m5_regression_shape():
    """The exact M5 bug shape: a latency observation (323) must never be numerically
    compared against a 0.3 error-rate threshold. The evaluator must refuse, not compare."""
    criteria = {
        "tool_name": "query_metrics",
        "comparison": "within_pct",
        "threshold": 0.3,
        "threshold_unit": "%",
        "threshold_metric_semantic": "error_rate",
        "threshold_source": "incident_context",
        "baseline_value": 304,
        "baseline_metric_semantic": "latency",
        "baseline_unit": "ms",
    }
    post_observation = MetricObservation(metric_name="latency", metric_semantic="latency", value=323, unit="ms", service="checkout-service", source_tool="query_metrics")

    outcome, result = evaluate_recovery(criteria, post_observation)

    assert outcome == "unverified"
    assert result["reason"] == "metric_semantic_mismatch"
    assert outcome != "verified_resolution"


def test_evaluate_recovery_accepts_compatible_normalized_comparison():
    criteria = {
        "tool_name": "query_metrics",
        "comparison": "lte",
        "threshold": 0.3,
        "threshold_unit": "%",
        "threshold_metric_semantic": "error_rate",
        "threshold_source": "incident_context",
        "baseline_value": 7.22,
        "baseline_metric_semantic": "error_rate",
        "baseline_unit": "%",
    }
    post_observation = MetricObservation(metric_name="5xx_error_rate", metric_semantic="error_rate", value=0.25, unit="%", service="checkout-service", source_tool="query_metrics")

    outcome, result = evaluate_recovery(criteria, post_observation)

    assert outcome == "verified_resolution"
    assert result["post_value"] == 0.25


def test_evaluate_recovery_relative_improvement_fails_closed_on_baseline_unit_mismatch():
    criteria = {
        "tool_name": "query_metrics",
        "comparison": "relative_improvement_gte",
        "threshold": 0.80,
        "threshold_source": "heuristic_relative_improvement",
        "baseline_value": 304,
        "baseline_metric_semantic": "latency",
        "baseline_unit": "ms",
    }
    # post observation with a different (incompatible) semantic than the recorded baseline
    post_observation = MetricObservation(metric_name="5xx_error_rate", metric_semantic="error_rate", value=1.0, unit="%", service="checkout-service", source_tool="query_metrics")

    outcome, result = evaluate_recovery(criteria, post_observation)

    assert outcome == "unverified"
