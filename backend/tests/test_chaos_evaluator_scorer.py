"""M8.6 offline tests: the deterministic chaos-evaluation scorer.

All fixtures are hand-built typed models (chaos_evaluator_fixtures.py) --
zero I/O, zero live infrastructure, no LLM judge. `test_chaos_evaluator_m8_5*`
covers the real, on-disk M8.5 artifact separately.
"""

from chaos.registry import load_all_scenarios
from chaos.schemas import ChaosScenario

from chaos_evaluator_fixtures import (
    make_clean_alert_payload,
    make_correct_chaos_001_hypothesis,
    make_evidence_id_summary,
    make_execution_record,
    make_grounding_result,
    make_incorrect_chaos_001_hypothesis,
    make_provider_source_summary,
    make_real_incident_run,
    make_restoration_result,
)
from evaluations.chaos.scorer import build_evaluation_record

SCENARIOS = load_all_scenarios()


def _chaos_001_scenario() -> ChaosScenario:
    return SCENARIOS["chaos-001"]


def _chaos_002_scenario() -> ChaosScenario:
    return SCENARIOS["chaos-002"]


def _chaos_003_scenario() -> ChaosScenario:
    return SCENARIOS["chaos-003"]


# ---------------------------------------------------------------------------
# Dimension scoring: affected_component / failure_mechanism / dependency /
# causal_consequence
# ---------------------------------------------------------------------------


def test_correct_chaos_001_hypothesis_scores_all_four_causal_dimensions_true():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_001_scenario(),
        execution_record=make_execution_record(),
        real_incident_run=make_real_incident_run(structured_causal_hypothesis=make_correct_chaos_001_hypothesis()),
    )
    dims = record.dimension_scores
    assert dims.affected_component_correct is True
    assert dims.failure_mechanism_correct is True
    assert dims.dependency_or_resource_correct is True
    assert dims.causal_consequence_correct is True
    assert record.causal_diagnosis_valid is True
    assert record.overall_real_incident_pass is True


def test_affected_component_miss_is_detected():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_001_scenario(),
        execution_record=make_execution_record(),
        real_incident_run=make_real_incident_run(structured_causal_hypothesis=make_incorrect_chaos_001_hypothesis()),
    )
    assert record.dimension_scores.affected_component_correct is False
    assert "affected_component_miss" in record.failure_taxonomy


def test_failure_mechanism_miss_is_detected():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_001_scenario(),
        execution_record=make_execution_record(),
        real_incident_run=make_real_incident_run(structured_causal_hypothesis=make_incorrect_chaos_001_hypothesis()),
    )
    assert record.dimension_scores.failure_mechanism_correct is False
    assert "failure_mechanism_miss" in record.failure_taxonomy


def test_dependency_match_is_detected():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_001_scenario(),
        execution_record=make_execution_record(),
        real_incident_run=make_real_incident_run(structured_causal_hypothesis=make_incorrect_chaos_001_hypothesis()),
    )
    assert record.dimension_scores.dependency_or_resource_correct is True
    assert "dependency_match" in record.failure_taxonomy


def test_consequence_match_is_detected():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_001_scenario(),
        execution_record=make_execution_record(),
        real_incident_run=make_real_incident_run(structured_causal_hypothesis=make_incorrect_chaos_001_hypothesis()),
    )
    assert record.dimension_scores.causal_consequence_correct is True
    assert "consequence_match" in record.failure_taxonomy


def test_incorrect_hypothesis_fails_causal_diagnosis_but_not_infrastructure_or_evidence():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_001_scenario(),
        execution_record=make_execution_record(),
        real_incident_run=make_real_incident_run(structured_causal_hypothesis=make_incorrect_chaos_001_hypothesis()),
    )
    assert record.infrastructure_valid is True
    assert record.evidence_pipeline_valid is True
    assert record.causal_diagnosis_valid is False
    assert record.overall_real_incident_pass is False


# ---------------------------------------------------------------------------
# Grounding
# ---------------------------------------------------------------------------


def test_grounding_failure_fails_causal_diagnosis_valid_even_with_correct_keywords():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_001_scenario(),
        execution_record=make_execution_record(),
        real_incident_run=make_real_incident_run(
            structured_causal_hypothesis=make_correct_chaos_001_hypothesis(),
            grounding_result=make_grounding_result(
                structured_causal_status="grounding_invalid",
                grounding_errors=["affected_component: populated primary assertion requires at least one 'supports' evidence reference"],
                grounding_valid=False,
            ),
        ),
    )
    assert record.dimension_scores.grounding_valid is False
    assert record.causal_diagnosis_valid is False
    assert "grounding_failed" in record.failure_taxonomy


# ---------------------------------------------------------------------------
# Evidence pipeline: mock evidence leak, foreign/invalid evidence IDs
# ---------------------------------------------------------------------------


def test_mock_provider_evidence_fails_evidence_pipeline_valid():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_001_scenario(),
        execution_record=make_execution_record(),
        real_incident_run=make_real_incident_run(
            provider_source_summary=make_provider_source_summary(
                query_metrics_provider_sources=["mock", "prometheus"], contains_mock_evidence=True, all_real_no_mock=False
            )
        ),
    )
    assert record.evidence_pipeline_valid is False
    assert "mock_evidence_leak" in record.failure_taxonomy
    assert "real_provider_evidence_failed" in record.failure_taxonomy


def test_invalid_evidence_id_fails_evidence_pipeline_valid():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_001_scenario(),
        execution_record=make_execution_record(),
        real_incident_run=make_real_incident_run(
            evidence_id_validation_summary=make_evidence_id_summary(
                total_evidence_ids=9,
                valid_count=8,
                invalid_count=1,
                invalid_examples=[{"evidence_id": "incident:REAL-INC-999:tool:query_metrics:obs-0", "status": "foreign_incident"}],
                all_valid=False,
            )
        ),
    )
    assert record.evidence_pipeline_valid is False
    assert "evidence_id_failure" in record.failure_taxonomy


# ---------------------------------------------------------------------------
# Alert contamination
# ---------------------------------------------------------------------------


def test_contaminated_alert_payload_fails_overall_pass():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_001_scenario(),
        execution_record=make_execution_record(),
        real_incident_run=make_real_incident_run(
            structured_causal_hypothesis=make_correct_chaos_001_hypothesis(),
            alert_payload_sent=make_clean_alert_payload(alert_text="chaos-001 SIGKILL fault injection detected"),
        ),
    )
    assert record.dimension_scores.alert_contamination_absent is False
    assert "alert_contamination_failure" in record.failure_taxonomy
    # Even with a fully correct hypothesis and healthy infra/evidence, a
    # contaminated payload must veto the overall pass.
    assert record.overall_real_incident_pass is False


# ---------------------------------------------------------------------------
# Chaos execution classification: benign recovery-poll timeout vs. a real
# infrastructure failure
# ---------------------------------------------------------------------------


def test_recovery_poll_timeout_after_successful_restoration_gets_precise_taxonomy():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_001_scenario(),
        execution_record=make_execution_record(final_status="failed", safe_error_classifications=["timeout_waiting_for_recovery"]),
        real_incident_run=make_real_incident_run(restoration_result=make_restoration_result(preflight_after_pass=True)),
    )
    assert "chaos_recovery_poll_timeout" in record.failure_taxonomy
    assert "chaos_execution_failed" not in record.failure_taxonomy
    assert record.infrastructure_valid is True


def test_real_infrastructure_failure_is_not_downgraded_to_benign():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_001_scenario(),
        execution_record=make_execution_record(
            final_status="failed",
            safe_error_classifications=["docker_command_failed"],
            restoration_status=None,
        ),
        real_incident_run=None,
    )
    assert "chaos_execution_failed" in record.failure_taxonomy
    assert "chaos_recovery_poll_timeout" not in record.failure_taxonomy
    assert record.infrastructure_valid is False


# ---------------------------------------------------------------------------
# chaos-002 / chaos-003: blocked, not silently scored as a failed diagnosis
# ---------------------------------------------------------------------------


def test_chaos_002_with_no_real_incident_run_is_blocked_not_scored_as_failed_diagnosis():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_002_scenario(),
        execution_record=None,
        real_incident_run=None,
    )
    assert record.live_validation_status == "blocked_not_live_validated"
    assert record.dimension_scores.affected_component_correct is None
    assert record.dimension_scores.failure_mechanism_correct is None
    assert record.causal_diagnosis_valid is None
    assert record.causal_diagnosis_valid is not False
    assert "threshold_contract_blocker" in record.failure_taxonomy
    assert record.overall_real_incident_pass is False


def test_chaos_003_with_no_real_incident_run_is_blocked_not_scored_as_failed_diagnosis():
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_003_scenario(),
        execution_record=None,
        real_incident_run=None,
    )
    assert record.live_validation_status == "blocked_not_live_validated"
    assert record.causal_diagnosis_valid is None
    assert "threshold_contract_blocker" in record.failure_taxonomy


def test_chaos_002_real_incident_run_supplied_anyway_still_does_not_score_diagnosis():
    """Even if a caller mistakenly supplies a real_incident_run for a
    not-live-accepted scenario, its causal dimensions must stay unscored
    (None), never False."""
    record = build_evaluation_record(
        evaluation_run_id="run-1",
        scenario=_chaos_002_scenario(),
        execution_record=None,
        real_incident_run=make_real_incident_run(scenario_id="chaos-002", structured_causal_hypothesis=make_correct_chaos_001_hypothesis()),
    )
    assert record.live_validation_status == "blocked_not_live_validated"
    assert record.dimension_scores.affected_component_correct is None
    assert record.causal_diagnosis_valid is None
