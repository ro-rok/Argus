"""M8.4 offline tests: ExecutionRecord schema validation, persistence, and
the agent-visible-projection contamination boundary."""

import json

import pytest
from pydantic import ValidationError

from chaos.controller.execution_record import (
    ARGUS_CHAOS_EXECUTION_RECORD_V1,
    ExecutionRecord,
    PhaseRecord,
    execution_artifact_path,
    load_execution_record,
    save_execution_record,
)
from chaos.controller.lifecycle import LIFECYCLE_ORDER, LifecyclePhase, PhaseStatus
from chaos.registry import load_all_scenarios
from chaos.schemas import to_agent_visible_alert

SCENARIOS = load_all_scenarios()


def _minimal_record(**overrides) -> ExecutionRecord:
    scenario = SCENARIOS["chaos-001"]
    fields = dict(
        execution_id="chaos-001-20260101T000000Z-deadbeef",
        scenario_id=scenario.scenario_id,
        scenario_contract_version=scenario.contract_version,
        target_service=scenario.target_service,
        observed_alert_service=scenario.observed_alert_service,
        fault_type=scenario.fault_type,
        dry_run=False,
        max_duration_seconds=scenario.max_duration_seconds,
        started_at="2026-01-01T00:00:00+00:00",
        phases=[PhaseRecord(phase=phase, status=PhaseStatus.PENDING) for phase in LIFECYCLE_ORDER],
        ground_truth_causal_dimensions=scenario.ground_truth_causal_dimensions.model_dump(),
        injection_spec_summary=scenario.injection_spec.model_dump(),
        agent_visible_alert=to_agent_visible_alert(scenario).model_dump(),
        final_status="completed",
    )
    fields.update(overrides)
    return ExecutionRecord(**fields)


def test_minimal_valid_record_constructs():
    record = _minimal_record()
    assert record.contract_version == ARGUS_CHAOS_EXECUTION_RECORD_V1
    assert len(record.phases) == len(LIFECYCLE_ORDER)


def test_extra_field_is_rejected():
    with pytest.raises(ValidationError):
        ExecutionRecord(**{**_minimal_record().model_dump(), "unexpected_field": "nope"})


def test_bad_final_status_is_rejected():
    with pytest.raises(ValidationError):
        _minimal_record(final_status="not_a_real_status")


def test_bad_error_classification_is_rejected():
    with pytest.raises(ValidationError):
        _minimal_record(safe_error_classifications=["totally_made_up_reason"])


def test_save_and_load_round_trip(tmp_path):
    record = _minimal_record()
    path = save_execution_record(record, artifacts_dir=tmp_path)
    assert path == execution_artifact_path(record.execution_id, artifacts_dir=tmp_path)
    assert path.exists()

    on_disk = json.loads(path.read_text())
    assert on_disk["execution_id"] == record.execution_id
    assert on_disk["contract_version"] == ARGUS_CHAOS_EXECUTION_RECORD_V1

    reloaded = load_execution_record(path)
    assert reloaded == record


# ---------------------------------------------------------------------------
# Agent-visible projection: ground truth and injection internals must never
# leak into it, mirroring test_chaos_isolation.py's M8.1 checks but exercised
# through the M8.4 execution record's own agent_visible_alert field.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("scenario_id", sorted(SCENARIOS))
def test_agent_visible_alert_field_excludes_ground_truth_and_injection_fields(scenario_id):
    scenario = SCENARIOS[scenario_id]
    record = _minimal_record(
        scenario_id=scenario.scenario_id,
        target_service=scenario.target_service,
        observed_alert_service=scenario.observed_alert_service,
        fault_type=scenario.fault_type,
        ground_truth_causal_dimensions=scenario.ground_truth_causal_dimensions.model_dump(),
        injection_spec_summary=scenario.injection_spec.model_dump(),
        agent_visible_alert=to_agent_visible_alert(scenario).model_dump(),
    )
    serialized_projection = json.dumps(record.agent_visible_alert)

    assert set(record.agent_visible_alert.keys()) == {"scenario_id", "alerting_service", "human_alert_description"}
    assert scenario.fault_type not in serialized_projection
    for field_name, value in scenario.ground_truth_causal_dimensions.model_dump().items():
        assert field_name not in serialized_projection
        assert str(value) not in serialized_projection
    if scenario.target_service != scenario.observed_alert_service:
        assert scenario.target_service not in serialized_projection


def test_full_execution_record_json_still_carries_ground_truth_for_controller_use():
    """The *full* record is controller-owned and is allowed to carry ground
    truth (see execution_record.py module docstring) -- only the nested
    agent_visible_alert projection is held to the exclusion contract above."""
    record = _minimal_record()
    full_json = json.dumps(record.model_dump(mode="json"))
    assert "affected_component" in full_json  # a ground_truth_causal_dimensions field name
