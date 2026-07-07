"""M7.4 final correctness closure, Item 3: incident-namespaced evidence-ID
contract (`app.agent.investigation.evidence_identity`). No LLM/graph/live
call anywhere in this file."""

import json

import pytest

from app.agent.investigation.evidence_identity import (
    EVIDENCE_ID_SCHEMA_V1,
    EVIDENCE_ID_SCHEMA_V2,
    RETRIEVAL_EVIDENCE_ID_PREFIX,
    build_tool_evidence_id,
    evidence_id_belongs_to_incident,
    parse_tool_evidence_id,
)


def test_v2_id_contains_the_incident_id():
    evidence_id = build_tool_evidence_id("INC-003", "query_metrics", 2)
    assert evidence_id == "incident:INC-003:tool:query_metrics:obs-2"
    assert "INC-003" in evidence_id


def test_v2_id_is_stable_through_json_serialization():
    evidence_id = build_tool_evidence_id("INC-003", "query_metrics", 2)
    round_tripped = json.loads(json.dumps({"evidence_id": evidence_id}))["evidence_id"]
    assert round_tripped == evidence_id


def test_v2_id_survives_redis_checkpointing_compatible_state_serialization():
    """LangGraph's RedisSaver persists graph state as JSON-serializable
    dicts -- a state dict containing evidence entries with V2 IDs must
    survive an equivalent dumps/loads round trip byte-for-byte."""
    state_fragment = {"evidence": [{"tool": "query_metrics", "evidence_id": build_tool_evidence_id("INC-003", "query_metrics", 2), "status": "ok"}]}
    round_tripped = json.loads(json.dumps(state_fragment))
    assert round_tripped == state_fragment


def test_v2_id_survives_mongo_compatible_persistence_serialization():
    """Mongo persistence goes through the same plain-dict/JSON-compatible
    shape as the evaluation record writer -- verified via an equivalent
    round trip (no real Mongo connection needed to prove string stability)."""
    record_fragment = {"evidence_ids": [build_tool_evidence_id("INC-025", "list_recent_deploys", 1)]}
    round_tripped = json.loads(json.dumps(record_fragment, sort_keys=True))
    assert round_tripped == record_fragment


def test_same_local_observation_number_differs_across_incidents():
    a = build_tool_evidence_id("INC-003", "query_metrics", 2)
    b = build_tool_evidence_id("INC-025", "query_metrics", 2)
    assert a != b


def test_foreign_incident_tool_evidence_id_rejected():
    evidence_id = build_tool_evidence_id("INC-004", "query_metrics", 2)
    assert evidence_id_belongs_to_incident(evidence_id, incident_id="INC-003") is False
    assert evidence_id_belongs_to_incident(evidence_id, incident_id="INC-004") is True


def test_malformed_incident_namespace_is_rejected():
    assert parse_tool_evidence_id("incident:INC-003tool:query_metrics:obs-2") is None
    assert parse_tool_evidence_id("incident::tool:query_metrics:obs-2") is None
    assert parse_tool_evidence_id("incident:INC-003:tool:query_metrics:obs-abc") is None


def test_empty_incident_id_is_rejected_when_building():
    with pytest.raises(ValueError):
        build_tool_evidence_id("", "query_metrics", 0)


def test_empty_tool_name_is_rejected_when_building():
    with pytest.raises(ValueError):
        build_tool_evidence_id("INC-003", "", 0)


def test_incident_id_or_tool_name_containing_colon_is_rejected():
    with pytest.raises(ValueError):
        build_tool_evidence_id("INC:003", "query_metrics", 0)
    with pytest.raises(ValueError):
        build_tool_evidence_id("INC-003", "query:metrics", 0)


def test_retrieval_ids_are_unaffected_by_the_v2_tool_contract():
    retrieval_id = f"{RETRIEVAL_EVIDENCE_ID_PREFIX}chunk-abc123"
    assert parse_tool_evidence_id(retrieval_id) is None  # not a tool ID at all
    assert evidence_id_belongs_to_incident(retrieval_id, incident_id="INC-003") is True  # always considered to belong


def test_historical_v1_tool_ids_remain_readable_without_rewriting():
    """Historical records use the plain `tool:<name>:obs-<n>` form -- must
    still parse and must always be considered to "belong" (membership-based
    trust only, never claimed to be globally unique)."""
    v1_id = "tool:query_metrics:obs-2"
    parsed = parse_tool_evidence_id(v1_id)
    assert parsed is not None
    assert parsed["schema"] == EVIDENCE_ID_SCHEMA_V1
    assert parsed["incident_id"] is None
    assert evidence_id_belongs_to_incident(v1_id, incident_id="INC-003") is True
    assert evidence_id_belongs_to_incident(v1_id, incident_id="INC-999") is True  # V1 IDs carry no incident namespace to check


def test_v1_documented_as_incident_local_not_globally_unique():
    assert EVIDENCE_ID_SCHEMA_V1 == "incident_local_by_membership"
    assert EVIDENCE_ID_SCHEMA_V2 == "explicit_incident_namespace"


def test_v2_id_parses_back_to_its_components():
    evidence_id = build_tool_evidence_id("INC-025", "list_recent_deploys", 1)
    parsed = parse_tool_evidence_id(evidence_id)
    assert parsed == {"schema": EVIDENCE_ID_SCHEMA_V2, "incident_id": "INC-025", "tool_name": "list_recent_deploys", "obs_index": 1}
