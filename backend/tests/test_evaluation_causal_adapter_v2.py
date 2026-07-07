"""ARGUS M7.4 HISTORICAL-FREEZE + FUTURE-PROVENANCE closure:
`evaluations.causal_adapter_v2` (`ARGUS_CAUSAL_ADAPTER_V2`) -- a second,
independent, deterministic, evaluation-only adapter for *future* structured
causal records, fail-closed on missing/unsupported contract-version
metadata, with NO legacy-context escape hatch of any kind. Never run against
a live incident in this file; the frozen `ARGUS_CAUSAL_ADAPTER_V1`
(`evaluations.causal_adapter`) is untouched and unused here."""

import pytest

from app.agent.investigation.causal_grounding import GROUNDING_CONTRACT_VERSION
from app.agent.investigation.causal_schemas import STRUCTURED_CAUSAL_SCHEMA_VERSION
from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V2
from evaluations.causal_adapter_v2 import ADAPTER_V2_RULES_VERSION, adapter_v2_rules_sha256, classify_contract_metadata, map_to_v2_label
from evaluations.schemas import IncidentEvaluationRecord

INC_001_LABEL = "checkout_promo_code_null_pointer_deploy"

VALID_METADATA = {
    "structured_causal_schema_version": STRUCTURED_CAUSAL_SCHEMA_VERSION,
    "grounding_contract_version": GROUNDING_CONTRACT_VERSION,
    "evidence_id_schema_version": EVIDENCE_ID_SCHEMA_V2,
}


def _record(**overrides) -> IncidentEvaluationRecord:
    base = dict(
        evaluator_version="ARGUS_E2E_CAUSAL_COMPARISON_V2", evaluation_run_id="test-run", incident_id="INC-001",
        service="checkout-service", expected_root_cause_label=INC_001_LABEL,
        predicted_root_cause_label="unresolved", root_cause_normalization_provenance="unresolved",
        decision_status="no_action_reported", evaluation_errors=[],
    )
    base.update(overrides)
    return IncidentEvaluationRecord(**base)


def _hypothesis(incident_id="INC-001", **field_overrides) -> dict:
    base = {
        "affected_component": {"value": "checkout-service", "evidence_references": [
            {"evidence_id": "retrieval:chunk-1", "relationship": "supports", "rationale": "x"}
        ], "uncertainty": None},
        "failure_mechanism": {"value": "promo code null pointer during checkout", "evidence_references": [
            {"evidence_id": f"incident:{incident_id}:tool:search_logs:obs-0", "relationship": "supports", "rationale": "x"}
        ], "uncertainty": None},
        "triggering_change_or_condition": None,
        "dependency_or_resource": None,
        "causal_consequence": {"value": "checkout 500 errors", "evidence_references": [
            {"evidence_id": "retrieval:chunk-1", "relationship": "supports", "rationale": "x"}
        ], "uncertainty": None},
        "alternative_hypotheses": [],
        "unresolved_questions": [],
    }
    base.update(field_overrides)
    return base


_EVIDENCE_IDS = ["retrieval:chunk-1", "incident:INC-001:tool:search_logs:obs-0"]


def test_adapter_v2_rules_version_is_distinct_from_v1():
    assert ADAPTER_V2_RULES_VERSION == "ARGUS_CAUSAL_ADAPTER_V2"


def test_missing_structured_hypothesis_returns_unresolved_and_incompatible():
    result = map_to_v2_label(_record(structured_causal_hypothesis=None))
    assert result.predicted_root_cause_label == "unresolved"
    assert result.grounding_valid is False
    assert result.contract_compatible is False


def test_fully_grounded_matching_v2_hypothesis_resolves_structured_exact():
    record = _record(
        structured_causal_hypothesis=_hypothesis(), evidence_ids=_EVIDENCE_IDS,
        structured_causal_contract_metadata=VALID_METADATA,
    )
    result = map_to_v2_label(record)
    assert result.predicted_root_cause_label == INC_001_LABEL
    assert result.provenance == "structured_exact"
    assert result.grounding_valid is True
    assert result.contract_compatible is True


# ---------------------------------------------------------------------------
# No legacy-context escape hatch: metadata-less records are unconditionally
# fail-closed. There is no parameter of any kind that can bypass this.
# ---------------------------------------------------------------------------


def test_missing_contract_metadata_fails_closed():
    record = _record(structured_causal_hypothesis=_hypothesis(), evidence_ids=_EVIDENCE_IDS, structured_causal_contract_metadata=None)
    result = map_to_v2_label(record)
    assert result.contract_compatible is False
    assert result.grounding_valid is False
    assert result.predicted_root_cause_label == "unresolved"
    assert result.contract_incompatibility_reason == "missing_contract_metadata"


def test_map_to_v2_label_has_no_legacy_context_parameter():
    """`legacy_run_context` was removed outright -- passing it must be a
    hard `TypeError`, not a silently-ignored kwarg."""
    record = _record(structured_causal_hypothesis=_hypothesis(), evidence_ids=_EVIDENCE_IDS, structured_causal_contract_metadata=None)
    with pytest.raises(TypeError):
        map_to_v2_label(record, legacy_run_context="argus-e2e-causal-comparison-v1-live-run-1")


def test_classify_contract_metadata_has_no_legacy_context_parameter():
    with pytest.raises(TypeError):
        classify_contract_metadata(None, legacy_run_context="anything")


def test_arbitrary_string_argument_cannot_bypass_missing_metadata():
    """There is no other keyword this module accepts that could plausibly
    smuggle a bypass through -- an unrecognized kwarg is a hard TypeError."""
    record = _record(structured_causal_hypothesis=_hypothesis(), evidence_ids=_EVIDENCE_IDS, structured_causal_contract_metadata=None)
    with pytest.raises(TypeError):
        map_to_v2_label(record, historical_run_context="argus-e2e-causal-comparison-v1-live-run-1")
    with pytest.raises(TypeError):
        map_to_v2_label(record, trust_as_historical=True)


def test_historical_record_is_never_labeled_v2():
    """A record shaped exactly like the frozen historical comparison's own
    records (V1-format evidence IDs, no contract metadata at all) must
    always be reported as contract_compatible=False by this V2 adapter --
    it must be routed to evaluations.causal_adapter instead, never processed
    here as if it were V2."""
    historical_shaped = _record(
        structured_causal_hypothesis={
            "affected_component": {"value": "checkout-service", "evidence_references": [
                {"evidence_id": "tool:search_logs:obs-0", "relationship": "supports", "rationale": "x"}
            ], "uncertainty": None},
            "failure_mechanism": {"value": "x", "evidence_references": [
                {"evidence_id": "tool:search_logs:obs-0", "relationship": "supports", "rationale": "x"}
            ], "uncertainty": None},
            "triggering_change_or_condition": None, "dependency_or_resource": None,
            "causal_consequence": {"value": "y", "evidence_references": [
                {"evidence_id": "retrieval:chunk-1", "relationship": "supports", "rationale": "x"}
            ], "uncertainty": None},
            "alternative_hypotheses": [], "unresolved_questions": [],
        },
        evidence_ids=["retrieval:chunk-1", "tool:search_logs:obs-0"],
        structured_causal_contract_metadata=None,
    )
    result = map_to_v2_label(historical_shaped)
    assert result.contract_compatible is False


def test_unsupported_structured_causal_schema_version_fails_closed():
    metadata = dict(VALID_METADATA, structured_causal_schema_version="ARGUS_STRUCTURED_CAUSAL_V99")
    record = _record(structured_causal_hypothesis=_hypothesis(), evidence_ids=_EVIDENCE_IDS, structured_causal_contract_metadata=metadata)
    result = map_to_v2_label(record)
    assert result.contract_compatible is False
    assert result.contract_incompatibility_reason == "unsupported_structured_causal_schema_version"


def test_unsupported_grounding_contract_version_fails_closed():
    metadata = dict(VALID_METADATA, grounding_contract_version="ARGUS_CAUSAL_GROUNDING_V1")
    record = _record(structured_causal_hypothesis=_hypothesis(), evidence_ids=_EVIDENCE_IDS, structured_causal_contract_metadata=metadata)
    result = map_to_v2_label(record)
    assert result.contract_compatible is False
    assert result.contract_incompatibility_reason == "unsupported_grounding_contract_version"


def test_unsupported_evidence_id_schema_version_fails_closed():
    metadata = dict(VALID_METADATA, evidence_id_schema_version="incident_local_by_membership")
    record = _record(structured_causal_hypothesis=_hypothesis(), evidence_ids=_EVIDENCE_IDS, structured_causal_contract_metadata=metadata)
    result = map_to_v2_label(record)
    assert result.contract_compatible is False
    assert result.contract_incompatibility_reason == "unsupported_evidence_id_schema_version"


def test_v1_format_evidence_id_rejected_even_with_valid_v2_metadata():
    """A genuinely-V2-tagged record whose evidence IDs are nonetheless
    V1-shaped must fail grounding re-verification -- this adapter never
    falls back to V1-compatibility mode, unconditionally."""
    hypothesis = _hypothesis()
    hypothesis["failure_mechanism"]["evidence_references"] = [
        {"evidence_id": "tool:search_logs:obs-0", "relationship": "supports", "rationale": "x"}
    ]
    record = _record(
        structured_causal_hypothesis=hypothesis, evidence_ids=["retrieval:chunk-1", "tool:search_logs:obs-0"],
        structured_causal_contract_metadata=VALID_METADATA,
    )
    result = map_to_v2_label(record)
    assert result.contract_compatible is True
    assert result.grounding_valid is False


def test_adapter_never_reads_raw_hypothesis_text():
    record = _record(
        structured_causal_hypothesis=None,
        raw_hypothesis_text="This is definitely the checkout promo code null pointer deploy regression.",
    )
    result = map_to_v2_label(record)
    assert result.predicted_root_cause_label == "unresolved"


def test_adapter_does_not_merely_trust_production_status():
    context_only = _hypothesis()
    context_only["affected_component"]["evidence_references"] = [
        {"evidence_id": "retrieval:chunk-1", "relationship": "context", "rationale": "x"}
    ]
    record = _record(
        structured_causal_hypothesis=context_only, evidence_ids=_EVIDENCE_IDS,
        structured_causal_contract_metadata=VALID_METADATA, structured_causal_status="ok",
    )
    result = map_to_v2_label(record)
    assert result.grounding_valid is False


def test_adapter_is_deterministic_same_input_twice():
    record = _record(structured_causal_hypothesis=_hypothesis(), evidence_ids=_EVIDENCE_IDS, structured_causal_contract_metadata=VALID_METADATA)
    assert map_to_v2_label(record) == map_to_v2_label(record)


def test_classify_contract_metadata_directly():
    assert classify_contract_metadata(VALID_METADATA) == (True, None)
    assert classify_contract_metadata(None) == (False, "missing_contract_metadata")


def test_result_forbids_unknown_fields():
    from pydantic import ValidationError

    from evaluations.causal_adapter_v2 import CausalAdapterV2Result

    with pytest.raises(ValidationError):
        CausalAdapterV2Result(
            predicted_root_cause_label="unresolved", candidate_labels=[], provenance="unresolved",
            matched_semantic_fields=[], missing_semantic_fields=[], grounding_valid=False, contract_compatible=False,
            unexpected_field="oops",
        )


def test_frozen_v1_adapter_rules_untouched():
    """This closure pass must not modify ARGUS_CAUSAL_ADAPTER_V1's rules or
    hash -- imported here only to prove the constant/module are unaffected
    by the new V2 adapter's existence."""
    from evaluations.causal_adapter import ADAPTER_RULES_VERSION, adapter_rules_sha256

    assert ADAPTER_RULES_VERSION == "ARGUS_CAUSAL_ADAPTER_V1"
    assert len(adapter_rules_sha256()) == 64


# ---------------------------------------------------------------------------
# Deterministic, pinned V2 adapter implementation hash.
# ---------------------------------------------------------------------------


def test_adapter_v2_rules_hash_is_deterministic():
    assert adapter_v2_rules_sha256() == adapter_v2_rules_sha256()
    assert len(adapter_v2_rules_sha256()) == 64


def test_adapter_v2_rules_hash_is_pinned():
    """Frozen expected-hash test -- if this ever fails, either V2's
    semantic-extraction policy, accepted contract-version triple, or the
    reused normalization rules file changed; that must be a deliberate,
    reviewed version bump, not a silent drift."""
    assert adapter_v2_rules_sha256() == "0d3c402a5d16b4867fca5919ecdf634b610cf577d0782d1441a42c0acc295955"
