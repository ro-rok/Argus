"""M7.2 Phase 5 tests: structural provenance checks.

Proves each check is implemented at exactly the granularity the frozen M7.1
`IncidentEvaluationRecord` schema supports, and that `not_assessable`/
`not_available` sentinels are reported honestly rather than inferred from
prose. No live provider or infrastructure.
"""

from dataclasses import dataclass

from evaluations import provenance
from evaluations.schemas import NOT_ASSESSABLE, NOT_AVAILABLE, IncidentEvaluationRecord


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
    )
    base.update(overrides)
    return IncidentEvaluationRecord(**base)


# ---------------------------------------------------------------------------
# Evidence-reference validity
# ---------------------------------------------------------------------------


def test_evidence_reference_validity_is_always_not_assessable():
    assert provenance.evidence_reference_validity([]) == NOT_ASSESSABLE
    assert provenance.evidence_reference_validity([_record()]) == NOT_ASSESSABLE


# ---------------------------------------------------------------------------
# Supported/contradicted consistency
# ---------------------------------------------------------------------------


def test_supported_contradicted_consistency_no_violations_for_valid_counts():
    records = [_record(supported_evidence_count=2, contradicted_evidence_count=1, missing_evidence_count=0)]
    assert provenance.supported_contradicted_consistency(records) == []


def test_supported_contradicted_consistency_allows_both_supported_and_contradicted_simultaneously():
    """No document-level exclusivity is imposed -- a hypothesis can have both
    supported and contradicted claims at once; that is not itself a defect."""
    records = [_record(supported_evidence_count=3, contradicted_evidence_count=2)]
    assert provenance.supported_contradicted_consistency(records) == []


def test_supported_contradicted_consistency_flags_negative_counts():
    records = [_record(supported_evidence_count=-1)]
    violations = provenance.supported_contradicted_consistency(records)
    assert len(violations) == 1
    assert violations[0].incident_id == "INC-001"
    assert "supported_evidence_count" in violations[0].reason


# ---------------------------------------------------------------------------
# Missing evidence summary
# ---------------------------------------------------------------------------


def test_missing_evidence_summary_aggregates_counts_and_incident_ids():
    records = [
        _record(incident_id="INC-001", missing_evidence_count=2),
        _record(incident_id="INC-002", missing_evidence_count=0),
        _record(incident_id="INC-003", missing_evidence_count=1),
    ]
    summary = provenance.missing_evidence_summary(records)
    assert summary.total_missing_evidence_count == 3
    assert summary.incidents_with_missing_evidence == ["INC-001", "INC-003"]


def test_missing_evidence_descriptions_are_not_available_not_fabricated():
    """The frozen schema has no descriptions field -- must report not_available,
    never infer text from raw_hypothesis_text or anywhere else."""
    summary = provenance.missing_evidence_summary([_record(missing_evidence_count=1)])
    assert summary.missing_evidence_descriptions == NOT_AVAILABLE


def test_missing_evidence_summary_empty_input():
    summary = provenance.missing_evidence_summary([])
    assert summary.total_missing_evidence_count == 0
    assert summary.incidents_with_missing_evidence == []


# ---------------------------------------------------------------------------
# Numeric provenance completeness
# ---------------------------------------------------------------------------


@dataclass
class _FakeObservation:
    metric_semantic: str | None
    value: float | None
    unit: str
    source_tool: str
    source_args: dict | None


def test_numeric_provenance_completeness_rate_all_complete():
    observations = [
        _FakeObservation(metric_semantic="latency", value=250.0, unit="ms", source_tool="query_metrics", source_args={}),
        _FakeObservation(metric_semantic="error_rate", value=0.5, unit="percent", source_tool="query_metrics", source_args={"service": "checkout-service"}),
    ]
    result = provenance.numeric_provenance_completeness_rate(observations)
    assert result == {"valid_count": 2, "incomplete_count": 0, "denominator": 2, "completeness_rate": 1.0}


def test_numeric_provenance_completeness_rate_flags_missing_fields():
    observations = [
        _FakeObservation(metric_semantic=None, value=250.0, unit="ms", source_tool="query_metrics", source_args={}),
        _FakeObservation(metric_semantic="latency", value=250.0, unit="", source_tool="query_metrics", source_args={}),
        _FakeObservation(metric_semantic="latency", value=None, unit="ms", source_tool="query_metrics", source_args={}),
        _FakeObservation(metric_semantic="latency", value=250.0, unit="ms", source_tool="", source_args={}),
        _FakeObservation(metric_semantic="latency", value=250.0, unit="ms", source_tool="query_metrics", source_args=None),
    ]
    result = provenance.numeric_provenance_completeness_rate(observations)
    assert result["valid_count"] == 0
    assert result["incomplete_count"] == 5
    assert result["completeness_rate"] == 0.0


def test_numeric_provenance_completeness_rate_empty_input_reports_none_not_zero():
    result = provenance.numeric_provenance_completeness_rate([])
    assert result == {"valid_count": 0, "incomplete_count": 0, "denominator": 0, "completeness_rate": None}


def test_numeric_provenance_completeness_rate_uses_the_real_production_dataclass():
    """Sanity-checks the pure function against the actual
    app.domain.metrics.MetricObservation shape, not just a look-alike fake."""
    import sys
    from pathlib import Path

    backend_dir = Path(__file__).resolve().parents[1]
    if str(backend_dir) not in sys.path:
        sys.path.insert(0, str(backend_dir))
    from app.domain.metrics import MetricObservation

    complete = MetricObservation(metric_name="latency_p95", metric_semantic="latency", value=300.0, unit="ms", service="checkout-service", source_tool="query_metrics", source_args={})
    incomplete = MetricObservation(metric_name="unknown_metric", metric_semantic=None, value=1.0, unit="", service="checkout-service", source_tool="query_metrics")
    result = provenance.numeric_provenance_completeness_rate([complete, incomplete])
    assert result["valid_count"] == 1
    assert result["incomplete_count"] == 1
    assert result["completeness_rate"] == 0.5


def test_aggregate_numeric_provenance_completeness_is_always_not_assessable_within_boundary():
    """MetricObservation is only ever populated outside the frozen M7 execution
    boundary (verify_recovery_node) -- no scored IncidentEvaluationRecord
    carries observation data, so the aggregate must stay not_assessable."""
    assert provenance.aggregate_numeric_provenance_completeness([]) == NOT_ASSESSABLE
    assert provenance.aggregate_numeric_provenance_completeness([_record()]) == NOT_ASSESSABLE
