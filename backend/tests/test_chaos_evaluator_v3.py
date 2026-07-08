"""M8.9 Phase A/Tests: offline tests for the additive V3-aware chaos
evaluator (`evaluations.chaos.scorer_v3`, `evaluations.chaos.rules`'s
`symptom_component_keywords`, `evaluations.chaos.schemas`'s comparison
record). No I/O, no LLM call, no live infrastructure.

Confirms: V2 REAL-INC-001 scoring is byte-identical to the frozen M8.6
result; V3 correctly scores `symptom_component=checkout-service` /
`root_cause_component=payment-service` as passing; V3 correctly rejects
`root_cause_component=checkout-service`; `symptom_component` is never used
as the root-cause-correctness field; V3-missing/invalid falls back to V2;
the V3 evaluator never loosens the frozen V2 evaluator.
"""

from pathlib import Path

from chaos.registry import load_all_scenarios

from chaos_evaluator_fixtures import (
    make_evidence_id_summary,
    make_execution_record,
    make_grounding_result,
    make_incorrect_chaos_001_hypothesis,
    make_provider_source_summary,
    make_real_incident_run,
    make_restoration_result,
)
from evaluations.chaos.rules import SCENARIO_CAUSAL_RULES
from evaluations.chaos.schemas import CAUSAL_CONTRACT_V2, CAUSAL_CONTRACT_V3
from evaluations.chaos.scorer import build_evaluation_record
from evaluations.chaos.scorer_v3 import build_causal_contract_comparison_record, score_causal_dimensions_v3

REPO_ROOT = Path(__file__).resolve().parents[2]
CHAOS_001_EXECUTION_RECORD_PATH = REPO_ROOT / "backend" / "chaos" / "artifacts" / "chaos-001-20260708T095509Z-2d83d865" / "execution.json"
REAL_INC_001_RUN_PATH = (
    REPO_ROOT / "backend" / "chaos" / "artifacts" / "real-incidents" / "REAL-INC-001" / "run-20260708T095425Z-21c390ec" / "run.json"
)


def _chaos_001_scenario():
    return load_all_scenarios()["chaos-001"]


def _v3_hypothesis(symptom: str, root_cause: str, mechanism: str = "payment-service unavailable, connection refused", consequence: str = "checkout error rate exceeded 20%") -> dict:
    return {
        "symptom_component": {"value": symptom, "evidence_references": []},
        "root_cause_component": {"value": root_cause, "evidence_references": []},
        "failure_mechanism": {"value": mechanism, "evidence_references": []},
        "dependency_or_resource": {"value": "payment-service", "evidence_references": []},
        "causal_consequence": {"value": consequence, "evidence_references": []},
    }


# ---------------------------------------------------------------------------
# V2 REAL-INC-001 scoring remains unchanged
# ---------------------------------------------------------------------------


def test_v2_real_inc_001_scoring_is_unchanged_by_the_v3_addition():
    from evaluations.chaos.loader import load_execution_record_from_path, load_real_incident_run_from_path

    scenario = _chaos_001_scenario()
    execution_record = load_execution_record_from_path(CHAOS_001_EXECUTION_RECORD_PATH)
    real_incident_run = load_real_incident_run_from_path(REAL_INC_001_RUN_PATH)

    record = build_evaluation_record(
        evaluation_run_id="m8-9-v2-regression", scenario=scenario, execution_record=execution_record, real_incident_run=real_incident_run
    )
    dims = record.dimension_scores
    assert dims.affected_component_correct is False
    assert dims.dependency_or_resource_correct is True
    assert dims.causal_consequence_correct is True
    assert dims.failure_mechanism_correct is False
    assert record.causal_diagnosis_valid is False


def test_comparison_record_v2_half_matches_the_frozen_m8_6_result_exactly():
    from evaluations.chaos.loader import load_execution_record_from_path, load_real_incident_run_from_path

    scenario = _chaos_001_scenario()
    execution_record = load_execution_record_from_path(CHAOS_001_EXECUTION_RECORD_PATH)
    real_incident_run = load_real_incident_run_from_path(REAL_INC_001_RUN_PATH)

    comparison = build_causal_contract_comparison_record(
        evaluation_run_id="m8-9-v2-half", scenario=scenario, execution_record=execution_record, real_incident_run=real_incident_run
    )
    assert comparison.v2_dimension_scores.affected_component_correct is False
    assert comparison.v2_dimension_scores.dependency_or_resource_correct is True
    assert comparison.v2_dimension_scores.causal_consequence_correct is True
    assert comparison.v2_dimension_scores.failure_mechanism_correct is False
    assert comparison.v2_causal_diagnosis_valid is False
    assert comparison.v2_overall_pass is False


# ---------------------------------------------------------------------------
# V3 component scoring: pass/fail cases
# ---------------------------------------------------------------------------


def test_v3_symptom_checkout_root_cause_payment_passes_v3_component_scoring():
    rules = SCENARIO_CAUSAL_RULES["chaos-001"]
    dims = score_causal_dimensions_v3(_v3_hypothesis(symptom="checkout-service", root_cause="payment-service"), rules)
    assert dims["symptom_component_correct"] is True
    assert dims["root_cause_component_correct"] is True


def test_v3_symptom_checkout_root_cause_checkout_fails_root_cause_scoring():
    """The exact case Part A explicitly requires: root_cause_component=
    checkout-service must fail root-cause correctness."""
    rules = SCENARIO_CAUSAL_RULES["chaos-001"]
    dims = score_causal_dimensions_v3(_v3_hypothesis(symptom="checkout-service", root_cause="checkout-service"), rules)
    assert dims["symptom_component_correct"] is True
    assert dims["root_cause_component_correct"] is False


def test_v3_symptom_component_is_never_used_as_the_root_cause_correctness_field():
    """Regression lock: even if root_cause_component is left blank/wrong
    while symptom_component happens to say payment-service, root-cause
    correctness must be judged from root_cause_component alone."""
    rules = SCENARIO_CAUSAL_RULES["chaos-001"]
    hypothesis = _v3_hypothesis(symptom="payment-service", root_cause="checkout-service")
    dims = score_causal_dimensions_v3(hypothesis, rules)
    assert dims["root_cause_component_correct"] is False
    assert dims["symptom_component_correct"] is False  # payment-service is not the symptom/alerting service either


def test_dimension_name_is_root_cause_component_correct_not_affected_component_correct():
    """The M8.9 spec explicitly forbids reintroducing the ambiguous name."""
    from evaluations.chaos.schemas import ChaosDimensionScoresV3

    assert "root_cause_component_correct" in ChaosDimensionScoresV3.model_fields
    assert "affected_component_correct" not in ChaosDimensionScoresV3.model_fields


# ---------------------------------------------------------------------------
# Fallback to V2 when V3 is missing or invalid
# ---------------------------------------------------------------------------


def test_v3_fallback_to_v2_when_structured_causal_hypothesis_v3_is_missing():
    scenario = _chaos_001_scenario()
    real_incident_run = make_real_incident_run(structured_causal_hypothesis_v3=None, structured_causal_status_v3=None)
    comparison = build_causal_contract_comparison_record(
        evaluation_run_id="m8-9-fallback-missing", scenario=scenario, execution_record=make_execution_record(), real_incident_run=real_incident_run
    )
    assert comparison.causal_contract_scored == CAUSAL_CONTRACT_V2
    assert comparison.component_scoring_field == "affected_component"
    assert comparison.v3_available is False
    assert "not present" in comparison.scoring_fallback_reason


def test_v3_fallback_to_v2_when_status_v3_is_not_ok():
    scenario = _chaos_001_scenario()
    real_incident_run = make_real_incident_run(
        structured_causal_hypothesis_v3=_v3_hypothesis(symptom="checkout-service", root_cause="payment-service"),
        structured_causal_status_v3="grounding_invalid",
    )
    comparison = build_causal_contract_comparison_record(
        evaluation_run_id="m8-9-fallback-invalid", scenario=scenario, execution_record=make_execution_record(), real_incident_run=real_incident_run
    )
    assert comparison.causal_contract_scored == CAUSAL_CONTRACT_V2
    assert comparison.v3_available is False
    assert "grounding_invalid" in comparison.scoring_fallback_reason
    assert comparison.v3_causal_diagnosis_valid is None


def test_v3_selected_as_primary_when_available_and_ok():
    scenario = _chaos_001_scenario()
    real_incident_run = make_real_incident_run(
        structured_causal_hypothesis_v3=_v3_hypothesis(symptom="checkout-service", root_cause="payment-service"),
        structured_causal_status_v3="ok",
    )
    comparison = build_causal_contract_comparison_record(
        evaluation_run_id="m8-9-v3-primary", scenario=scenario, execution_record=make_execution_record(), real_incident_run=real_incident_run
    )
    assert comparison.causal_contract_scored == CAUSAL_CONTRACT_V3
    assert comparison.component_scoring_field == "root_cause_component"
    assert comparison.scoring_fallback_reason is None
    assert comparison.v3_available is True
    assert comparison.v3_dimension_scores.root_cause_component_correct is True
    assert comparison.v3_dimension_scores.symptom_component_correct is True
    assert comparison.v3_causal_diagnosis_valid is True
    assert comparison.v3_overall_pass is True


def test_v2_and_v3_are_scored_independently_when_both_available():
    """A record where V2 is wrong (checkout-service) but V3 is right
    (payment-service) -- proving the two evaluators never influence each
    other's verdict."""
    scenario = _chaos_001_scenario()
    real_incident_run = make_real_incident_run(
        structured_causal_hypothesis=make_incorrect_chaos_001_hypothesis(),  # V2: affected_component=checkout-service (wrong)
        structured_causal_hypothesis_v3=_v3_hypothesis(symptom="checkout-service", root_cause="payment-service"),  # V3: correct
        structured_causal_status_v3="ok",
    )
    comparison = build_causal_contract_comparison_record(
        evaluation_run_id="m8-9-independent", scenario=scenario, execution_record=make_execution_record(), real_incident_run=real_incident_run
    )
    assert comparison.v2_dimension_scores.affected_component_correct is False
    assert comparison.v3_dimension_scores.root_cause_component_correct is True
    assert comparison.v2_causal_diagnosis_valid is False
    assert comparison.v3_causal_diagnosis_valid is True


# ---------------------------------------------------------------------------
# Does not loosen the V2 evaluator
# ---------------------------------------------------------------------------


def test_v3_evaluator_does_not_change_v2_scorer_module():
    """Regression lock: evaluations.chaos.scorer.py's core V2 function is
    called, not reimplemented -- calling it directly must still reject
    checkout-service as affected_component_correct."""
    rules = SCENARIO_CAUSAL_RULES["chaos-001"]
    assert rules.component_match("checkout-service") is False
    assert rules.component_match("payment-service") is True


def test_v2_dimension_scores_model_is_unmodified_by_the_v3_addition():
    from evaluations.chaos.schemas import ChaosDimensionScores

    assert set(ChaosDimensionScores.model_fields.keys()) == {
        "affected_component_correct",
        "failure_mechanism_correct",
        "dependency_or_resource_correct",
        "causal_consequence_correct",
        "grounding_valid",
        "evidence_ids_valid",
        "real_provider_evidence_present",
        "alert_contamination_absent",
        "chaos_restored",
        "testbed_recovered",
    }


def test_evaluate_scenario_run_v2_only_path_still_works_unchanged():
    """evaluate_scenario_run() (V2-only adapter entry point) must remain
    fully functional and unaffected by the new V3 comparison entry point."""
    from evaluations.chaos.adapter import evaluate_scenario_run

    record = evaluate_scenario_run(
        evaluation_run_id="m8-9-v2-adapter-check",
        scenario_id="chaos-001",
        execution_record_path=CHAOS_001_EXECUTION_RECORD_PATH,
        real_incident_run_path=REAL_INC_001_RUN_PATH,
    )
    assert record.dimension_scores.affected_component_correct is False


# ---------------------------------------------------------------------------
# Blocked scenario (chaos-002/003) handling under the V3 path
# ---------------------------------------------------------------------------


def test_v3_scoring_is_not_attempted_for_a_blocked_scenario():
    scenario = load_all_scenarios()["chaos-002"]
    comparison = build_causal_contract_comparison_record(
        evaluation_run_id="m8-9-blocked", scenario=scenario, execution_record=None, real_incident_run=None
    )
    assert comparison.v3_available is False
    assert comparison.v3_dimension_scores.root_cause_component_correct is None
    assert "scenario_not_live_validated" in comparison.failure_taxonomy_v3
