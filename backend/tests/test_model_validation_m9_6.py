"""M9.6 offline tests: scenario-resolution mapping for the extended Suite A
scorer, and the REAL-INC-004/005 model-validation input builders. No live
provider calls. Requires the REAL-INC-004/005 run artifacts to exist on
disk (frozen by this milestone's live runs) -- mirrors M9.3's
test_model_validation_inputs.py, which has the same dependency on
REAL-INC-001/002/003 already existing."""

from evaluations.model_validation.build_inputs_m9_6 import (
    build_all_m9_6_inputs,
    build_real_inc_004_input,
    build_real_inc_005_input,
)
from evaluations.model_validation.diagnosis_schema import ModelDiagnosisOutput
from evaluations.model_validation.scoring import (
    SUITE_A_SCENARIO_ID_BY_INCIDENT,
    _resolve_suite_a_scenario_id,
    score_diagnosis,
)


def test_scenario_resolution_defaults_preserved_for_original_three_incidents():
    assert _resolve_suite_a_scenario_id("REAL-INC-001") == "chaos-001"
    assert _resolve_suite_a_scenario_id("REAL-INC-002") == "chaos-001"
    assert _resolve_suite_a_scenario_id("REAL-INC-003") == "chaos-001"


def test_scenario_resolution_covers_the_two_new_m9_6_incidents():
    assert _resolve_suite_a_scenario_id("REAL-INC-004") == "chaos-002"
    assert _resolve_suite_a_scenario_id("REAL-INC-005") == "chaos-003"


def test_scenario_resolution_falls_back_to_chaos_001_for_unknown_incident_ids():
    assert _resolve_suite_a_scenario_id("REAL-INC-999") == "chaos-001"


def test_suite_a_scenario_mapping_has_no_stray_entries():
    assert set(SUITE_A_SCENARIO_ID_BY_INCIDENT) == {
        "REAL-INC-001",
        "REAL-INC-002",
        "REAL-INC-003",
        "REAL-INC-004",
        "REAL-INC-005",
    }


def test_build_real_inc_004_input_reads_the_real_frozen_artifact():
    model_input = build_real_inc_004_input()
    assert model_input.source_incident_id == "REAL-INC-004"
    assert model_input.suite == "suite_a_real_incident"
    assert model_input.service == "checkout-service"
    assert model_input.input_sha256
    assert model_input.evidence_items
    assert all(item.evidence_id in model_input.allowed_evidence_ids for item in model_input.evidence_items)


def test_build_real_inc_005_input_reads_the_real_frozen_artifact():
    model_input = build_real_inc_005_input()
    assert model_input.source_incident_id == "REAL-INC-005"
    assert model_input.suite == "suite_a_real_incident"
    assert model_input.service == "product-catalog-service"
    assert model_input.input_sha256


def test_build_all_m9_6_inputs_returns_exactly_two_cases():
    inputs = build_all_m9_6_inputs()
    assert len(inputs) == 2
    assert {i.source_incident_id for i in inputs} == {"REAL-INC-004", "REAL-INC-005"}


def test_m9_6_inputs_are_deterministic_across_rebuilds():
    first = build_all_m9_6_inputs()
    second = build_all_m9_6_inputs()
    assert [i.input_sha256 for i in first] == [i.input_sha256 for i in second]


def test_scoring_real_inc_004_uses_chaos_002_rules_not_chaos_001():
    model_input = build_real_inc_004_input()
    diagnosis = ModelDiagnosisOutput(
        symptom_component="checkout-service",
        root_cause_component="payment-service",
        failure_mechanism="payment-service latency exceeded checkout-service's timeout",
        dependency_or_resource="checkout-service depends on payment-service",
        causal_consequence="checkout-service reported elevated latency and timeout errors",
        evidence_ids_used=model_input.allowed_evidence_ids[:1],
        explanation="test",
        confidence=0.7,
    )
    score = score_diagnosis(diagnosis, model_input)
    assert "chaos-002" in score.scored_with
    assert score.dimension_scores["failure_mechanism_correct"] is True


def test_scoring_real_inc_005_uses_chaos_003_rules():
    model_input = build_real_inc_005_input()
    diagnosis = ModelDiagnosisOutput(
        symptom_component="product-catalog-service",
        root_cause_component="product-catalog-service",
        failure_mechanism="product-catalog-service experienced CPU resource pressure",
        dependency_or_resource="product-catalog-service's own CPU allocation",
        causal_consequence="product-catalog-service latency increased under load",
        evidence_ids_used=model_input.allowed_evidence_ids[:1],
        explanation="test",
        confidence=0.7,
    )
    score = score_diagnosis(diagnosis, model_input)
    assert "chaos-003" in score.scored_with
    assert score.dimension_scores["failure_mechanism_correct"] is True
