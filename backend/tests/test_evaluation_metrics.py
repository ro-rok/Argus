"""M7.2 Phase 2 + Phase 4 tests: objective scoring and operational
aggregations. Pure unit tests over hand-built `IncidentEvaluationRecord`
instances -- no live provider or infrastructure.
"""

from evaluations import metrics
from evaluations.normalization import UNRESOLVED
from evaluations.schemas import IncidentEvaluationRecord


def _record(**overrides) -> IncidentEvaluationRecord:
    base = dict(
        evaluator_version="ARGUS_E2E_OFFLINE_FIXTURE_V1",
        evaluation_run_id="run-0001",
        incident_id="INC-001",
        service="checkout-service",
        category="deploy_regression",
        expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
        predicted_root_cause_label="checkout_promo_code_null_pointer_deploy",
        root_cause_normalization_provenance="deterministic_keyword",
        root_cause_correct=True,
        expected_category_label="checkout_deploy_regression",
        predicted_category_label="checkout_deploy_regression",
        category_normalization_provenance="deterministic_keyword",
        category_correct=True,
        decision_status="no_action_reported",
        retrieval_hit_at_2=True,
        evidence_sufficient=True,
        escalation_status=False,
        tool_success_count=1,
        tool_failure_count=0,
        evidence_rounds=1,
        investigation_latency_ms=500.0,
    )
    base.update(overrides)
    return IncidentEvaluationRecord(**base)


# ---------------------------------------------------------------------------
# scored_records / denominator gating
# ---------------------------------------------------------------------------


def test_scored_records_excludes_fatal_evaluation_errors():
    ok = _record(incident_id="INC-001")
    errored = _record(incident_id="INC-002", evaluation_errors=["graph_invocation_failed"])
    assert metrics.scored_records([ok, errored]) == [ok]


# ---------------------------------------------------------------------------
# Root-cause Hit@1
# ---------------------------------------------------------------------------


def test_root_cause_hit_at_1_basic():
    records = [
        _record(incident_id="INC-001", root_cause_correct=True),
        _record(incident_id="INC-002", root_cause_correct=False, predicted_root_cause_label="wrong_label"),
    ]
    result = metrics.root_cause_hit_at_1(records)
    assert result.numerator == 1
    assert result.denominator == 2
    assert result.rate == 0.5
    assert result.unresolved_count == 0


def test_root_cause_hit_at_1_unresolved_counts_as_incorrect_and_stays_in_denominator():
    records = [
        _record(incident_id="INC-001", root_cause_correct=True),
        _record(
            incident_id="INC-002",
            root_cause_correct=False,
            predicted_root_cause_label=UNRESOLVED,
            root_cause_normalization_provenance=UNRESOLVED,
        ),
    ]
    result = metrics.root_cause_hit_at_1(records)
    assert result.denominator == 2
    assert result.numerator == 1
    assert result.unresolved_count == 1


def test_root_cause_hit_at_1_excludes_only_fatal_evaluation_errors():
    records = [
        _record(incident_id="INC-001", root_cause_correct=True),
        _record(incident_id="INC-002", evaluation_errors=["provider_timeout"], root_cause_correct=None, predicted_root_cause_label=UNRESOLVED),
    ]
    result = metrics.root_cause_hit_at_1(records)
    assert result.denominator == 1
    assert result.numerator == 1


def test_root_cause_hit_at_1_empty_input():
    result = metrics.root_cause_hit_at_1([])
    assert result.numerator == 0
    assert result.denominator == 0
    assert result.rate is None
    assert result.unresolved_count == 0


# ---------------------------------------------------------------------------
# Category Hit@1
# ---------------------------------------------------------------------------


def test_category_hit_at_1_only_counts_records_with_category_scoring_performed():
    records = [
        _record(incident_id="INC-001", category_correct=True),
        _record(incident_id="INC-002", category_correct=None, predicted_category_label=None, category_normalization_provenance=None),
    ]
    result = metrics.category_hit_at_1(records)
    assert result.denominator == 1
    assert result.numerator == 1


# ---------------------------------------------------------------------------
# Retrieval Hit@2
# ---------------------------------------------------------------------------


def test_retrieval_hit_at_2_independent_of_root_cause_correctness():
    records = [
        _record(incident_id="INC-001", root_cause_correct=False, retrieval_hit_at_2=True),
        _record(incident_id="INC-002", root_cause_correct=True, retrieval_hit_at_2=False),
    ]
    result = metrics.retrieval_hit_at_2(records)
    assert result.numerator == 1
    assert result.denominator == 2
    assert result.rate == 0.5
    assert result.per_incident == {"INC-001": True, "INC-002": False}


def test_retrieval_hit_at_2_excludes_records_where_not_computed():
    records = [
        _record(incident_id="INC-001", retrieval_hit_at_2=True),
        _record(incident_id="INC-002", retrieval_hit_at_2=None),
    ]
    result = metrics.retrieval_hit_at_2(records)
    assert result.denominator == 1


# ---------------------------------------------------------------------------
# Service / category breakdown
# ---------------------------------------------------------------------------


def test_service_breakdown_groups_by_real_service_field():
    records = [
        _record(incident_id="INC-001", service="checkout-service", root_cause_correct=True),
        _record(incident_id="INC-002", service="checkout-service", root_cause_correct=False, predicted_root_cause_label="x"),
        _record(incident_id="INC-003", service="payment-service", root_cause_correct=True, expected_root_cause_label="payment_payflow_partial_gateway_outage", predicted_root_cause_label="payment_payflow_partial_gateway_outage"),
    ]
    breakdown = metrics.service_breakdown(records)
    assert breakdown["checkout-service"].incident_count == 2
    assert breakdown["checkout-service"].correct_count == 1
    assert breakdown["checkout-service"].accuracy == 0.5
    assert breakdown["payment-service"].incident_count == 1
    assert breakdown["payment-service"].accuracy == 1.0


def test_category_breakdown_returns_none_when_no_category_data():
    records = [_record(incident_id="INC-001", category=None)]
    assert metrics.category_breakdown(records) is None


def test_category_breakdown_groups_by_real_category_field():
    records = [
        _record(incident_id="INC-001", category="deploy_regression", root_cause_correct=True),
        _record(incident_id="INC-002", category="dependency_outage", root_cause_correct=False, predicted_root_cause_label="x", expected_root_cause_label="payment_payflow_partial_gateway_outage"),
    ]
    breakdown = metrics.category_breakdown(records)
    assert breakdown is not None
    assert breakdown["deploy_regression"].accuracy == 1.0
    assert breakdown["dependency_outage"].accuracy == 0.0


# ---------------------------------------------------------------------------
# Evidence sufficiency / escalation / tool success
# ---------------------------------------------------------------------------


def test_evidence_sufficiency_rate():
    records = [_record(incident_id="INC-001", evidence_sufficient=True), _record(incident_id="INC-002", evidence_sufficient=False)]
    result = metrics.evidence_sufficiency_rate(records)
    assert result.numerator == 1 and result.denominator == 2 and result.rate == 0.5


def test_escalation_rate():
    records = [_record(incident_id="INC-001", escalation_status=True), _record(incident_id="INC-002", escalation_status=False)]
    result = metrics.escalation_rate(records)
    assert result.numerator == 1 and result.denominator == 2 and result.rate == 0.5


def test_tool_success_rate_sums_across_records():
    records = [
        _record(incident_id="INC-001", tool_success_count=2, tool_failure_count=1),
        _record(incident_id="INC-002", tool_success_count=1, tool_failure_count=0),
    ]
    result = metrics.tool_success_rate(records)
    assert result.successful_count == 3
    assert result.failure_count == 1
    assert result.denominator == 4
    assert result.rate == 0.75


def test_tool_success_rate_zero_tool_calls_reports_none_rate():
    records = [_record(incident_id="INC-001", tool_success_count=0, tool_failure_count=0)]
    result = metrics.tool_success_rate(records)
    assert result.denominator == 0
    assert result.rate is None


# ---------------------------------------------------------------------------
# Evidence rounds
# ---------------------------------------------------------------------------


def test_evidence_round_stats_empty_input_is_explicit_none():
    result = metrics.evidence_round_stats([])
    assert result.average is None
    assert result.median is None
    assert result.maximum is None
    assert result.count == 0


def test_evidence_round_stats_basic():
    records = [_record(incident_id=f"INC-{i}", evidence_rounds=r) for i, r in enumerate([1, 2, 3])]
    result = metrics.evidence_round_stats(records)
    assert result.average == 2.0
    assert result.median == 2
    assert result.maximum == 3
    assert result.count == 3


# ---------------------------------------------------------------------------
# Latency percentiles -- boundary tests
# ---------------------------------------------------------------------------


def test_latency_percentiles_empty_data():
    result = metrics.latency_percentiles([])
    assert result.p50_ms is None
    assert result.p95_ms is None
    assert result.count == 0


def test_latency_percentiles_one_value():
    records = [_record(incident_id="INC-001", investigation_latency_ms=100.0)]
    result = metrics.latency_percentiles(records)
    assert result.p50_ms == 100.0
    assert result.p95_ms == 100.0
    assert result.count == 1


def test_latency_percentiles_two_values():
    records = [
        _record(incident_id="INC-001", investigation_latency_ms=100.0),
        _record(incident_id="INC-002", investigation_latency_ms=200.0),
    ]
    result = metrics.latency_percentiles(records)
    # linear interpolation: rank = 0.5 * (2-1) = 0.5 -> halfway between 100 and 200
    assert result.p50_ms == 150.0
    # rank = 0.95 * 1 = 0.95 -> 100 + 0.95*(200-100) = 195.0
    assert result.p95_ms == 195.0


def test_latency_percentiles_odd_count():
    values = [100.0, 200.0, 300.0, 400.0, 500.0]
    records = [_record(incident_id=f"INC-{i}", investigation_latency_ms=v) for i, v in enumerate(values)]
    result = metrics.latency_percentiles(records)
    # rank = 0.5 * 4 = 2.0 -> exactly index 2 -> 300.0
    assert result.p50_ms == 300.0
    # rank = 0.95 * 4 = 3.8 -> between index 3 (400) and 4 (500): 400 + .8*100 = 480
    assert result.p95_ms == 480.0


def test_latency_percentiles_even_count():
    values = [100.0, 200.0, 300.0, 400.0]
    records = [_record(incident_id=f"INC-{i}", investigation_latency_ms=v) for i, v in enumerate(values)]
    result = metrics.latency_percentiles(records)
    # rank = 0.5 * 3 = 1.5 -> between index 1 (200) and 2 (300): 250.0
    assert result.p50_ms == 250.0
    # rank = 0.95 * 3 = 2.85 -> between index 2 (300) and 3 (400): 300 + .85*100 = 385
    assert result.p95_ms == 385.0


def test_latency_percentiles_excludes_records_without_a_latency_value():
    records = [
        _record(incident_id="INC-001", investigation_latency_ms=100.0),
        _record(incident_id="INC-002", investigation_latency_ms=None),
    ]
    result = metrics.latency_percentiles(records)
    assert result.count == 1
    assert result.p50_ms == 100.0
