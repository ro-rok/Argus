"""M7.4 final correctness closure, Item 3 (+ M7.4 final contract consistency
closure, Item 2): incident-namespaced, fail-closed evidence-ID contract
(`app.agent.investigation.evidence_identity`). No LLM/graph/live call
anywhere in this file."""

import json

import pytest

from app.agent.investigation.evidence_identity import (
    EVIDENCE_ID_SCHEMA_V1,
    EVIDENCE_ID_SCHEMA_V2,
    RETRIEVAL_EVIDENCE_ID_PREFIX,
    build_tool_evidence_id,
    parse_tool_evidence_id,
    validate_evidence_id,
)

# ---------------------------------------------------------------------------
# build_tool_evidence_id
# ---------------------------------------------------------------------------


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


def test_empty_incident_id_is_rejected_when_building():
    with pytest.raises(ValueError):
        build_tool_evidence_id("", "query_metrics", 0)


def test_empty_tool_name_is_rejected_when_building():
    with pytest.raises(ValueError):
        build_tool_evidence_id("INC-003", "", 0)


def test_whitespace_only_incident_id_is_rejected_when_building():
    with pytest.raises(ValueError):
        build_tool_evidence_id("   ", "query_metrics", 0)


def test_leading_trailing_whitespace_incident_id_is_rejected_when_building():
    with pytest.raises(ValueError):
        build_tool_evidence_id(" INC-003 ", "query_metrics", 0)


def test_leading_trailing_whitespace_tool_name_is_rejected_when_building():
    with pytest.raises(ValueError):
        build_tool_evidence_id("INC-003", " query_metrics ", 0)


def test_incident_id_or_tool_name_containing_colon_is_rejected():
    with pytest.raises(ValueError):
        build_tool_evidence_id("INC:003", "query_metrics", 0)
    with pytest.raises(ValueError):
        build_tool_evidence_id("INC-003", "query:metrics", 0)


def test_negative_observation_index_is_rejected_when_building():
    with pytest.raises(ValueError):
        build_tool_evidence_id("INC-003", "query_metrics", -1)


def test_boolean_observation_index_is_rejected_when_building():
    """`bool` is a Python subclass of `int` -- must still be explicitly
    rejected rather than silently accepted as 0/1."""
    with pytest.raises(ValueError):
        build_tool_evidence_id("INC-003", "query_metrics", True)
    with pytest.raises(ValueError):
        build_tool_evidence_id("INC-003", "query_metrics", False)


def test_float_observation_index_is_rejected_when_building():
    with pytest.raises(ValueError):
        build_tool_evidence_id("INC-003", "query_metrics", 1.5)


def test_v2_id_parses_back_to_its_components():
    evidence_id = build_tool_evidence_id("INC-025", "list_recent_deploys", 1)
    parsed = parse_tool_evidence_id(evidence_id)
    assert parsed == {"schema": EVIDENCE_ID_SCHEMA_V2, "incident_id": "INC-025", "tool_name": "list_recent_deploys", "obs_index": 1}


def test_malformed_incident_namespace_is_rejected():
    assert parse_tool_evidence_id("incident:INC-003tool:query_metrics:obs-2") is None
    assert parse_tool_evidence_id("incident::tool:query_metrics:obs-2") is None
    assert parse_tool_evidence_id("incident:INC-003:tool:query_metrics:obs-abc") is None


def test_v1_documented_as_incident_local_not_globally_unique():
    assert EVIDENCE_ID_SCHEMA_V1 == "incident_local_by_membership"
    assert EVIDENCE_ID_SCHEMA_V2 == "explicit_incident_namespace"


def test_historical_v1_tool_ids_remain_parseable_without_rewriting():
    v1_id = "tool:query_metrics:obs-2"
    parsed = parse_tool_evidence_id(v1_id)
    assert parsed is not None
    assert parsed["schema"] == EVIDENCE_ID_SCHEMA_V1
    assert parsed["incident_id"] is None


# ---------------------------------------------------------------------------
# validate_evidence_id -- fail-closed, typed schema mode.
# ---------------------------------------------------------------------------


def test_valid_v2_tool_id_under_v2_schema():
    evidence_id = build_tool_evidence_id("INC-003", "query_metrics", 2)
    result = validate_evidence_id(evidence_id, current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is True
    assert result.status == "valid_v2_tool"


def test_valid_v2_tool_id_also_accepted_under_v1_compatibility_mode():
    """V1-compatibility mode is a superset -- it accepts genuine V2-format
    IDs too (with the same ownership check), it just additionally tolerates
    the historical V1 shape."""
    evidence_id = build_tool_evidence_id("INC-003", "query_metrics", 2)
    result = validate_evidence_id(evidence_id, current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V1)
    assert result.valid is True
    assert result.status == "valid_v2_tool"


def test_valid_v1_tool_id_in_explicit_v1_compatibility_mode():
    result = validate_evidence_id("tool:query_metrics:obs-2", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V1)
    assert result.valid is True
    assert result.status == "valid_v1_tool"


def test_v1_tool_id_rejected_in_v2_only_mode():
    result = validate_evidence_id("tool:query_metrics:obs-2", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False
    assert result.status == "unsupported_schema"


def test_valid_retrieval_id():
    result = validate_evidence_id(f"{RETRIEVAL_EVIDENCE_ID_PREFIX}chunk-abc123", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is True
    assert result.status == "valid_retrieval"


def test_empty_retrieval_id_rejected():
    result = validate_evidence_id("retrieval:", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False


def test_whitespace_only_retrieval_doc_id_rejected():
    result = validate_evidence_id("retrieval:   ", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False


def test_malformed_prefix_rejected():
    result = validate_evidence_id("incident:INC-003tool:query_metrics:obs-2", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False
    assert result.status == "malformed"


def test_malformed_v2_id_rejected():
    result = validate_evidence_id("incident:INC-003:tool:query_metrics:obs-abc", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False
    assert result.status == "malformed"


def test_unknown_prefix_rejected():
    result = validate_evidence_id("carrier_pigeon:abc", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False
    assert result.status == "unknown_prefix"


def test_foreign_incident_rejected():
    evidence_id = build_tool_evidence_id("INC-004", "query_metrics", 2)
    result = validate_evidence_id(evidence_id, current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False
    assert result.status == "foreign_incident"

    same_incident_result = validate_evidence_id(evidence_id, current_incident_id="INC-004", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert same_incident_result.valid is True


def test_negative_observation_index_rejected_by_validator():
    result = validate_evidence_id("incident:INC-003:tool:query_metrics:obs--1", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False
    assert result.status == "invalid_observation_index"


def test_negative_observation_index_rejected_for_v1_shape_too():
    result = validate_evidence_id("tool:query_metrics:obs--1", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V1)
    assert result.valid is False
    assert result.status == "invalid_observation_index"


def test_empty_identifier_rejected():
    result = validate_evidence_id("", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False
    assert result.status == "empty_identifier"


def test_whitespace_only_identifier_rejected():
    result = validate_evidence_id("   ", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False
    assert result.status == "empty_identifier"


def test_leading_trailing_whitespace_identifier_rejected():
    result = validate_evidence_id(" retrieval:chunk-1", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False
    assert result.status == "malformed"

    result2 = validate_evidence_id("retrieval:chunk-1 ", current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result2.valid is False
    assert result2.status == "malformed"


def test_same_local_observation_number_produces_different_v2_ids_and_both_validate_independently():
    a = build_tool_evidence_id("INC-003", "query_metrics", 2)
    b = build_tool_evidence_id("INC-025", "query_metrics", 2)
    assert a != b
    assert validate_evidence_id(a, current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2).valid is True
    assert validate_evidence_id(b, current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2).valid is False
    assert validate_evidence_id(b, current_incident_id="INC-003", schema_version=EVIDENCE_ID_SCHEMA_V2).status == "foreign_incident"


# ---------------------------------------------------------------------------
# HISTORICAL-FREEZE + FUTURE-PROVENANCE closure, Item 2: unsupported
# schema_version values must fail closed BEFORE any ID is parsed/accepted --
# `EvidenceIdSchema` is only a static Literal type hint, so a Python caller
# can still pass an arbitrary runtime string.
# ---------------------------------------------------------------------------

_UNSUPPORTED_SCHEMA = "not_a_real_schema_version"


def test_unsupported_schema_rejects_valid_retrieval_id():
    result = validate_evidence_id("retrieval:chunk-1", current_incident_id="INC-003", schema_version=_UNSUPPORTED_SCHEMA)
    assert result.status == "unsupported_schema"
    assert result.valid is False


def test_unsupported_schema_rejects_valid_v2_tool_id():
    evidence_id = build_tool_evidence_id("INC-003", "query_metrics", 2)
    result = validate_evidence_id(evidence_id, current_incident_id="INC-003", schema_version=_UNSUPPORTED_SCHEMA)
    assert result.status == "unsupported_schema"


def test_unsupported_schema_rejects_valid_v1_tool_id():
    result = validate_evidence_id("tool:query_metrics:obs-2", current_incident_id="INC-003", schema_version=_UNSUPPORTED_SCHEMA)
    assert result.status == "unsupported_schema"


def test_unsupported_schema_rejects_malformed_tool_id():
    result = validate_evidence_id("tool:query_metrics:obs-abc", current_incident_id="INC-003", schema_version=_UNSUPPORTED_SCHEMA)
    assert result.status == "unsupported_schema"


def test_unsupported_schema_rejects_unknown_prefix():
    result = validate_evidence_id("carrier_pigeon:abc", current_incident_id="INC-003", schema_version=_UNSUPPORTED_SCHEMA)
    assert result.status == "unsupported_schema"


def test_unsupported_schema_rejects_empty_id():
    result = validate_evidence_id("", current_incident_id="INC-003", schema_version=_UNSUPPORTED_SCHEMA)
    assert result.status == "unsupported_schema"


def test_unsupported_schema_check_runs_before_empty_check():
    """Even an empty string must report `unsupported_schema`, not
    `empty_identifier`, when `schema_version` itself is invalid -- proving
    the schema-version gate runs first."""
    result = validate_evidence_id("   ", current_incident_id="INC-003", schema_version=_UNSUPPORTED_SCHEMA)
    assert result.status == "unsupported_schema"


# ---------------------------------------------------------------------------
# Canonical internal components: the validator accepts only strings the
# canonical builder could actually have produced.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("evidence_id", [
    "incident: INC-001:tool:query_metrics:obs-0",
    "incident:INC-001:tool: query_metrics:obs-0",
    "incident:INC-001 :tool:query_metrics:obs-0",
    "incident:INC-001:tool:query_metrics :obs-0",
    "incident:INC-001\t:tool:query_metrics:obs-0",
    "incident:INC-001:tool:query\tmetrics:obs-0",
])
def test_noncanonical_v2_identifiers_rejected(evidence_id):
    result = validate_evidence_id(evidence_id, current_incident_id="INC-001", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False


def test_noncanonical_incident_component_rejected():
    result = validate_evidence_id("incident:INC-001 :tool:query_metrics:obs-0", current_incident_id="INC-001", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False
    assert result.status == "malformed"


def test_noncanonical_tool_component_rejected():
    result = validate_evidence_id("incident:INC-001:tool:query_metrics :obs-0", current_incident_id="INC-001", schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert result.valid is False
    assert result.status == "malformed"


def test_canonical_builder_output_always_accepted_under_v2():
    for incident_id, tool_name, obs_index in [("INC-003", "query_metrics", 2), ("INC-999", "search_logs", 0), ("inc-with-dashes", "list_recent_deploys", 12)]:
        evidence_id = build_tool_evidence_id(incident_id, tool_name, obs_index)
        result = validate_evidence_id(evidence_id, current_incident_id=incident_id, schema_version=EVIDENCE_ID_SCHEMA_V2)
        assert result.valid is True, evidence_id
        assert result.status == "valid_v2_tool"
