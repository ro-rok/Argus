"""M8.1 offline contract tests for the frozen ARGUS_CHAOS_SCENARIO_V1 schema.

No Docker, no Prometheus, no live services, no provider calls anywhere in
this file -- these tests validate the Pydantic contract in
backend/chaos/schemas.py only.
"""

import copy

import pytest
import yaml
from pydantic import ValidationError

from chaos.schemas import (
    ARGUS_CHAOS_SCENARIO_V1,
    ChaosScenario,
)
from chaos.registry import SCENARIOS_DIR, load_scenario


def _valid_scenario_dict(fault_type: str = "process_termination") -> dict:
    base = {
        "scenario_id": "chaos-test-001",
        "contract_version": ARGUS_CHAOS_SCENARIO_V1,
        "title": "Test scenario",
        "target_service": "payment-service",
        "observed_alert_service": "checkout-service",
        "fault_type": fault_type,
        "ground_truth_causal_dimensions": {
            "affected_component": "payment-service process",
            "failure_mechanism": "hard termination causes connection failures",
            "triggering_change_or_condition": "chaos controller sends SIGKILL",
            "dependency_or_resource": "checkout-service's HTTP dependency on payment-service",
            "causal_consequence": "checkout-service 5xx spike",
        },
        "expected_observable_signals": [
            {
                "observed_on_service": "checkout-service",
                "metric_semantic": "error_rate",
                "comparison": "greater_than_or_equal",
                "threshold_value": 20.0,
                "threshold_unit": "percent",
                "human_alert_description": "checkout-service 5xx rate above threshold",
            }
        ],
        "recovery_spec": {
            "recovery_metric_semantic": "error_rate",
            "comparison": "less_than_or_equal",
            "recovery_threshold_value": 1.0,
            "recovery_threshold_unit": "percent",
            "sustained_seconds": 60,
            "description": "recovered once error rate falls back below 1%",
        },
        "max_duration_seconds": 300,
        "safety_allowlisted_services": ["payment-service"],
        "description": "optional description",
    }
    if fault_type == "process_termination":
        base["injection_spec"] = {
            "fault_type": "process_termination",
            "target_container_name": "payment-service",
            "termination_signal": "SIGKILL",
            "duration_seconds": 120,
        }
    elif fault_type == "latency_injection":
        base["injection_spec"] = {
            "fault_type": "latency_injection",
            "target_operation": "POST /charge",
            "injected_latency_ms": 9000,
            "duration_seconds": 180,
        }
    elif fault_type == "resource_pressure":
        base["target_service"] = "product-catalog-service"
        base["observed_alert_service"] = "product-catalog-service"
        base["safety_allowlisted_services"] = ["product-catalog-service"]
        base["injection_spec"] = {
            "fault_type": "resource_pressure",
            "resource_type": "cpu",
            "pressure_target_percent": 85.0,
            "safety_cap_percent": 90.0,
            "duration_seconds": 120,
        }
    else:
        raise AssertionError(f"unhandled fault_type in test fixture: {fault_type}")
    return base


# ---------------------------------------------------------------------------
# Valid parse per fault type
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fault_type", ["process_termination", "latency_injection", "resource_pressure"])
def test_valid_scenario_parses_for_each_fault_type(fault_type):
    scenario = ChaosScenario(**_valid_scenario_dict(fault_type))
    assert scenario.fault_type == fault_type
    assert scenario.contract_version == ARGUS_CHAOS_SCENARIO_V1


# ---------------------------------------------------------------------------
# Contract version enforcement
# ---------------------------------------------------------------------------


def test_contract_version_wrong_value_rejected():
    data = _valid_scenario_dict()
    data["contract_version"] = "ARGUS_CHAOS_SCENARIO_V2"
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


def test_contract_version_missing_rejected():
    data = _valid_scenario_dict()
    del data["contract_version"]
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


# ---------------------------------------------------------------------------
# scenario_id machine-safety
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad_id", ["Chaos 001", "CHAOS_001", "", "chaos_001!", "-chaos", "chaos--001"])
def test_scenario_id_rejects_non_machine_safe_values(bad_id):
    data = _valid_scenario_dict()
    data["scenario_id"] = bad_id
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


# ---------------------------------------------------------------------------
# Closed service/fault vocabularies
# ---------------------------------------------------------------------------


def test_target_service_rejects_unknown_service_slug():
    data = _valid_scenario_dict()
    data["target_service"] = "unknown-service"
    data["safety_allowlisted_services"] = ["unknown-service"]
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


def test_observed_alert_service_rejects_unknown_service_slug():
    data = _valid_scenario_dict()
    data["observed_alert_service"] = "unknown-service"
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


def test_fault_type_rejects_unknown_literal_value():
    data = _valid_scenario_dict()
    data["fault_type"] = "network_partition"
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


def test_scenario_fault_type_mismatched_with_injection_spec_rejected():
    data = _valid_scenario_dict("process_termination")
    data["injection_spec"] = _valid_scenario_dict("latency_injection")["injection_spec"]
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


# ---------------------------------------------------------------------------
# Ground-truth causal dimensions -- all 5 required, non-empty
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "field_name",
    [
        "affected_component",
        "failure_mechanism",
        "triggering_change_or_condition",
        "dependency_or_resource",
        "causal_consequence",
    ],
)
def test_missing_required_causal_ground_truth_field_rejected(field_name):
    data = _valid_scenario_dict()
    del data["ground_truth_causal_dimensions"][field_name]
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


@pytest.mark.parametrize(
    "field_name",
    [
        "affected_component",
        "failure_mechanism",
        "triggering_change_or_condition",
        "dependency_or_resource",
        "causal_consequence",
    ],
)
def test_empty_string_causal_ground_truth_field_rejected(field_name):
    data = _valid_scenario_dict()
    data["ground_truth_causal_dimensions"][field_name] = "   "
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


# ---------------------------------------------------------------------------
# Resource-pressure safety bounds
# ---------------------------------------------------------------------------


def test_resource_pressure_spec_rejects_pressure_target_exceeding_safety_cap():
    data = _valid_scenario_dict("resource_pressure")
    data["injection_spec"]["pressure_target_percent"] = 95.0
    data["injection_spec"]["safety_cap_percent"] = 90.0
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


def test_resource_pressure_spec_rejects_safety_cap_over_100_percent():
    data = _valid_scenario_dict("resource_pressure")
    data["injection_spec"]["safety_cap_percent"] = 110.0
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


# ---------------------------------------------------------------------------
# Metric-semantic / unit compatibility
# ---------------------------------------------------------------------------


def test_expected_observable_signal_rejects_incompatible_metric_semantic_and_unit_pair():
    data = _valid_scenario_dict()
    data["expected_observable_signals"][0]["metric_semantic"] = "latency"
    data["expected_observable_signals"][0]["threshold_unit"] = "percent"
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


def test_recovery_spec_rejects_incompatible_metric_semantic_and_unit_pair():
    data = _valid_scenario_dict()
    data["recovery_spec"]["recovery_metric_semantic"] = "latency"
    data["recovery_spec"]["recovery_threshold_unit"] = "percent"
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


def test_recovery_spec_rejects_invalid_comparison_literal():
    data = _valid_scenario_dict()
    data["recovery_spec"]["comparison"] = "roughly_equal"
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


# ---------------------------------------------------------------------------
# Duration / safety-allowlist cross-field invariants
# ---------------------------------------------------------------------------


def test_injection_duration_exceeding_max_duration_seconds_rejected():
    data = _valid_scenario_dict()
    data["injection_spec"]["duration_seconds"] = 400
    data["max_duration_seconds"] = 300
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


def test_target_service_not_in_safety_allowlist_rejected():
    data = _valid_scenario_dict()
    data["safety_allowlisted_services"] = ["checkout-service"]
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


# ---------------------------------------------------------------------------
# extra="forbid" at every nesting level
# ---------------------------------------------------------------------------


def test_unknown_field_rejected_at_top_level_and_nested():
    data = _valid_scenario_dict()
    data["unexpected_top_level_field"] = "nope"
    with pytest.raises(ValidationError):
        ChaosScenario(**data)

    data = _valid_scenario_dict()
    data["ground_truth_causal_dimensions"]["unexpected_nested_field"] = "nope"
    with pytest.raises(ValidationError):
        ChaosScenario(**data)


# ---------------------------------------------------------------------------
# YAML round-trip stability for the 3 committed scenarios
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("scenario_file", ["chaos-001.yaml", "chaos-002.yaml", "chaos-003.yaml"])
def test_scenario_round_trips_through_yaml_dump_and_reparse_without_loss(scenario_file):
    original = load_scenario(SCENARIOS_DIR / scenario_file)
    dumped = original.model_dump(mode="json")
    yaml_text = yaml.safe_dump(copy.deepcopy(dumped))
    reloaded_data = yaml.safe_load(yaml_text)
    reparsed = ChaosScenario(**reloaded_data)
    assert reparsed == original
