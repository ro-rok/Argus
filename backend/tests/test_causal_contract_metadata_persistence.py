"""M7.4 final contract consistency closure, Item 4B: contract-version
metadata must survive state/persistence serialization and reach evaluation-
record construction, without ever being retroactively attached to a
historical record that predates it. No LLM/graph/live call anywhere in this
file."""

import inspect
import json

from app.agent.investigation.causal_grounding import GROUNDING_CONTRACT_VERSION
from app.agent.investigation.causal_schemas import STRUCTURED_CAUSAL_SCHEMA_VERSION, StructuredCausalContractMetadata
from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V2
from app.agent.investigation.state import initial_state
from evaluations.schemas import IncidentEvaluationRecord

VALID_METADATA = {
    "structured_causal_schema_version": STRUCTURED_CAUSAL_SCHEMA_VERSION,
    "grounding_contract_version": GROUNDING_CONTRACT_VERSION,
    "evidence_id_schema_version": EVIDENCE_ID_SCHEMA_V2,
}


def test_initial_state_has_no_contract_metadata_yet():
    state = initial_state("alert", "checkout-service", ["s1"], incident_id="INC-001")
    assert state["structured_causal_contract_metadata"] is None


def test_metadata_survives_state_round_trip():
    """LangGraph merges node return dicts into state; a state fragment
    carrying the metadata must survive an equivalent JSON round trip exactly
    like the rest of `IncidentState` (Redis/Mongo-compatible)."""
    metadata = StructuredCausalContractMetadata(**VALID_METADATA)
    state_fragment = {"structured_causal_contract_metadata": metadata.model_dump(mode="json")}
    round_tripped = json.loads(json.dumps(state_fragment))
    assert round_tripped == state_fragment


def test_metadata_reaches_incident_evaluation_record_construction():
    record = IncidentEvaluationRecord(
        evaluator_version="TEST_V1", evaluation_run_id="test-run", incident_id="INC-001", service="checkout-service",
        expected_root_cause_label="x", predicted_root_cause_label="unresolved", root_cause_normalization_provenance="unresolved",
        decision_status="no_action_reported", structured_causal_contract_metadata=VALID_METADATA,
    )
    assert record.structured_causal_contract_metadata == VALID_METADATA


def test_metadata_survives_incident_evaluation_record_json_persistence_round_trip():
    record = IncidentEvaluationRecord(
        evaluator_version="TEST_V1", evaluation_run_id="test-run", incident_id="INC-001", service="checkout-service",
        expected_root_cause_label="x", predicted_root_cause_label="unresolved", root_cause_normalization_provenance="unresolved",
        decision_status="no_action_reported", structured_causal_contract_metadata=VALID_METADATA,
    )
    dumped = json.loads(json.dumps(record.model_dump(mode="json")))
    reloaded = IncidentEvaluationRecord(**dumped)
    assert reloaded.structured_causal_contract_metadata == VALID_METADATA


def test_historical_record_without_the_field_defaults_to_none_not_silently_v2():
    """A record shaped exactly like a pre-this-closure-pass historical
    record (no `structured_causal_contract_metadata` key at all, exactly
    like ARGUS_E2E_BASELINE_V1's own frozen records.json) must still parse,
    with the field defaulting to `None` -- never silently populated as if it
    were a genuine V2 record."""
    historical_shaped = dict(
        evaluator_version="ARGUS_E2E_BASELINE_V1", evaluation_run_id="argus-e2e-baseline-v1-live-run-1", incident_id="INC-001",
        service="checkout-service", expected_root_cause_label="x", predicted_root_cause_label="unresolved",
        root_cause_normalization_provenance="unresolved", decision_status="no_action_reported",
    )
    record = IncidentEvaluationRecord(**historical_shaped)
    assert record.structured_causal_contract_metadata is None


def test_live_runner_propagates_contract_metadata_into_the_record_fields():
    """Source-level guarantee (same convention as
    test_causal_schemas.py's `inspect.getsource` checks): the per-incident
    record-construction path in `evaluations.live_runner` must read
    `structured_causal_contract_metadata` out of accumulated graph state and
    pass it into `IncidentEvaluationRecord`, gated by `hypothesis_reached`
    exactly like the sibling `structured_causal_hypothesis`/
    `structured_causal_status` fields already are."""
    from evaluations import live_runner

    source = inspect.getsource(live_runner._run_and_score_one_incident)
    assert "structured_causal_contract_metadata=" in source
    assert 'accumulated.get("structured_causal_contract_metadata")' in source


def test_nodes_attach_contract_metadata_using_the_live_contract_constants():
    """Source-level guarantee that `hypothesis_generator_node` builds the
    metadata from the actual imported version constants, not hardcoded
    duplicate strings that could silently drift out of sync."""
    from app.agent.investigation import nodes

    source = inspect.getsource(nodes.hypothesis_generator_node)
    assert "StructuredCausalContractMetadata(" in source
    assert "structured_causal_schema_version=STRUCTURED_CAUSAL_SCHEMA_VERSION" in source
    assert "grounding_contract_version=GROUNDING_CONTRACT_VERSION" in source
    assert "evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2" in source
