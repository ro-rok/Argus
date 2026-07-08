"""M8.5 offline tests: the real-incident run must require the incident's own
structured hypothesis to have been produced and validated under
ARGUS_CAUSAL_GROUNDING_V2, with zero grounding errors -- this module reads
(never recomputes) production's own already-persisted grounding result."""

from app.agent.investigation.causal_grounding import GROUNDING_CONTRACT_VERSION
from chaos.real_incident.grounding_check import evaluate_grounding


def _state(*, status: str, grounding_contract_version: str | None, errors: list[str] | None = None) -> dict:
    return {
        "structured_causal_status": status,
        "structured_causal_contract_metadata": (
            {
                "structured_causal_schema_version": "ARGUS_STRUCTURED_CAUSAL_V2",
                "grounding_contract_version": grounding_contract_version,
                "evidence_id_schema_version": "explicit_incident_namespace",
            }
            if grounding_contract_version is not None
            else None
        ),
        "structured_causal_grounding_errors": errors or [],
    }


def test_ok_status_under_current_contract_with_no_errors_is_valid():
    state = _state(status="ok", grounding_contract_version=GROUNDING_CONTRACT_VERSION)
    result = evaluate_grounding(state)
    assert result.ran_under_current_grounding_contract is True
    assert result.grounding_valid is True


def test_grounding_invalid_status_is_never_valid_even_with_no_listed_errors():
    state = _state(status="grounding_invalid", grounding_contract_version=GROUNDING_CONTRACT_VERSION, errors=["affected_component: populated primary assertion requires..."])
    result = evaluate_grounding(state)
    assert result.grounding_valid is False


def test_missing_contract_metadata_is_never_valid():
    state = _state(status="ok", grounding_contract_version=None)
    result = evaluate_grounding(state)
    assert result.ran_under_current_grounding_contract is False
    assert result.grounding_valid is False


def test_historical_v1_contract_version_is_never_valid_for_a_real_m8_5_run():
    state = _state(status="ok", grounding_contract_version="ARGUS_CAUSAL_GROUNDING_V1")
    result = evaluate_grounding(state)
    assert result.ran_under_current_grounding_contract is False
    assert result.grounding_valid is False


def test_generation_failed_status_is_never_valid():
    state = _state(status="generation_failed", grounding_contract_version=GROUNDING_CONTRACT_VERSION)
    result = evaluate_grounding(state)
    assert result.grounding_valid is False


def test_missing_state_fields_degrade_to_unavailable_not_a_crash():
    result = evaluate_grounding({})
    assert result.structured_causal_status == "unavailable"
    assert result.grounding_valid is False
