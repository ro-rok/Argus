"""M7.4 confidence repair: `evaluations.confidence_diagnostics` -- pure
aggregation over hand-built `IncidentEvaluationRecord` objects. No live
provider call anywhere in this file."""

from evaluations.confidence_diagnostics import (
    component_names,
    confidence_separation,
    confidence_variance,
    modal_confidence_percentage,
    pairwise_component_correlations,
    per_component_missing_rate,
    per_component_variance,
    unique_confidence_values,
)
from evaluations.schemas import IncidentEvaluationRecord


def _record(incident_id: str, confidence: float | None, components: dict | None = None, **overrides) -> IncidentEvaluationRecord:
    base = dict(
        evaluator_version="TEST_V1", evaluation_run_id="test-run", incident_id=incident_id, service="checkout-service",
        expected_root_cause_label="x", predicted_root_cause_label="unresolved", root_cause_normalization_provenance="unresolved",
        decision_status="no_action_reported", deterministic_confidence=confidence, confidence_components=components,
        evaluation_errors=[],
    )
    base.update(overrides)
    return IncidentEvaluationRecord(**base)


def test_detects_the_historical_modal_collapse_pattern():
    """23 of 24 scored incidents at exactly 0.55 -- the actual defect this
    diagnostic exists to catch mechanically."""
    records = [_record(f"INC-{i:03d}", 0.55, {"tool_success_rate": 1.0}) for i in range(23)]
    records.append(_record("INC-024", 0.42, {"tool_success_rate": 0.5}))
    modal_value, modal_pct = modal_confidence_percentage(records)
    assert modal_value == 0.55
    assert abs(modal_pct - 23 / 24) < 1e-9
    assert unique_confidence_values(records) == 2


def test_healthy_distribution_has_many_unique_values_and_low_modal_percentage():
    records = [_record(f"INC-{i:03d}", 0.1 * i, {"tool_success_rate": 1.0}) for i in range(1, 10)]
    assert unique_confidence_values(records) == 9
    _modal_value, modal_pct = modal_confidence_percentage(records)
    assert modal_pct < 0.5


def test_confidence_variance_none_with_fewer_than_two_scored_records():
    assert confidence_variance([_record("INC-1", 0.5)]) is None
    assert confidence_variance([]) is None


def test_confidence_variance_zero_when_all_identical():
    records = [_record(f"INC-{i}", 0.55) for i in range(5)]
    assert confidence_variance(records) == 0.0


def test_confidence_variance_positive_when_values_differ():
    records = [_record("INC-1", 0.1), _record("INC-2", 0.9)]
    assert confidence_variance(records) > 0.0


def test_component_names_collects_across_records():
    records = [_record("INC-1", 0.5, {"a": 0.1, "b": 0.2}), _record("INC-2", 0.6, {"a": 0.3, "c": 0.4})]
    assert component_names(records) == {"a", "b", "c"}


def test_per_component_missing_rate():
    records = [_record("INC-1", 0.5, {"a": 0.1}), _record("INC-2", 0.6, {"b": 0.2})]
    rates = per_component_missing_rate(records)
    assert rates["a"] == 0.5  # present in only 1 of 2 records
    assert rates["b"] == 0.5


def test_per_component_variance_flags_a_constant_component():
    records = [_record(f"INC-{i}", 0.5, {"retrieval_support": 0.0, "tool_success_rate": float(i) / 10}) for i in range(5)]
    variances = per_component_variance(records)
    assert variances["retrieval_support"] == 0.0  # constant across every record -- exactly the modal-collapse smell
    assert variances["tool_success_rate"] > 0.0


def test_pairwise_component_correlations_perfect_correlation():
    records = [_record(f"INC-{i}", 0.5, {"a": float(i), "b": float(i) * 2}) for i in range(5)]
    correlations = pairwise_component_correlations(records)
    assert abs(correlations[("a", "b")] - 1.0) < 1e-9


def test_confidence_separation_correct_vs_incorrect():
    records = [
        _record("INC-1", 0.9, root_cause_correct=True),
        _record("INC-2", 0.8, root_cause_correct=True),
        _record("INC-3", 0.2, root_cause_correct=False),
        _record("INC-4", 0.3, root_cause_correct=False),
    ]
    separation = confidence_separation(records, group_fn=lambda r: r.root_cause_correct)
    assert separation["true_mean"] > separation["false_mean"]
    assert separation["gap"] > 0
    assert separation["true_count"] == 2
    assert separation["false_count"] == 2


def test_confidence_separation_excludes_none_group():
    records = [_record("INC-1", 0.9, root_cause_correct=True), _record("INC-2", 0.5, root_cause_correct=None)]
    separation = confidence_separation(records, group_fn=lambda r: r.root_cause_correct)
    assert separation["true_count"] == 1
    assert separation["false_count"] == 0
    assert separation["false_mean"] is None
