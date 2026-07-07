"""M7.4A: production-owned structured causal hypothesis contract. No live
provider/graph call anywhere in this file -- pure Pydantic construction and
source-text checks."""

import inspect

import pytest
from pydantic import ValidationError

from app.agent.investigation import causal_grounding, causal_schemas
from app.agent.investigation.causal_schemas import CausalAssertion, EvidenceReference, StructuredCausalHypothesis

# Strings that must never appear in production causal-schema/grounding source
# -- these are evaluation-only concepts (V1 labels, normalization internals)
# and must never leak into the production contract.
_FORBIDDEN_SUBSTRINGS = (
    "benchmark_label", "expected_label", "root_cause_id", "canonical_cause",
    "required_group", "normalization_alias", "expected_root_cause_label", "expected_category_label",
)


@pytest.mark.parametrize("module", [causal_schemas, causal_grounding])
def test_production_causal_modules_contain_no_benchmark_specific_concepts(module):
    source = inspect.getsource(module)
    for forbidden in _FORBIDDEN_SUBSTRINGS:
        assert forbidden not in source, f"{module.__name__} must not reference {forbidden!r}"


def test_production_causal_modules_do_not_import_evaluations():
    for module in (causal_schemas, causal_grounding):
        source = inspect.getsource(module)
        assert "import evaluations" not in source
        assert "from evaluations" not in source


def _assertion(**overrides) -> CausalAssertion:
    base = dict(value="outbound HTTP connection pool leak", evidence_references=[], uncertainty=None)
    base.update(overrides)
    return CausalAssertion(**base)


def test_valid_structured_causal_hypothesis_constructs():
    hyp = StructuredCausalHypothesis(
        affected_component=_assertion(value="checkout-service"),
        failure_mechanism=_assertion(),
        causal_consequence=_assertion(value="elevated 5xx error rate"),
    )
    assert hyp.triggering_change_or_condition is None
    assert hyp.alternative_hypotheses == []


def test_structured_causal_hypothesis_rejects_unknown_top_level_field():
    with pytest.raises(ValidationError):
        StructuredCausalHypothesis(
            affected_component=_assertion(), failure_mechanism=_assertion(), causal_consequence=_assertion(),
            unexpected_field="oops",
        )


def test_causal_assertion_rejects_unknown_field():
    with pytest.raises(ValidationError):
        CausalAssertion(value="x", unexpected_field="oops")


def test_evidence_reference_rejects_unknown_field():
    with pytest.raises(ValidationError):
        EvidenceReference(evidence_id="retrieval:abc", relationship="supports", rationale="x", unexpected_field="oops")


def test_evidence_reference_rejects_invalid_relationship():
    with pytest.raises(ValidationError):
        EvidenceReference(evidence_id="retrieval:abc", relationship="maybe", rationale="x")


def test_causal_assertion_with_evidence_references_round_trips():
    assertion = _assertion(evidence_references=[EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="matches runbook")])
    assert assertion.evidence_references[0].evidence_id == "retrieval:chunk-1"


# ---------------------------------------------------------------------------
# M7.4 final contract consistency closure, Item 4A: non-empty values.
# ---------------------------------------------------------------------------


def test_required_assertion_value_cannot_be_empty():
    with pytest.raises(ValidationError):
        _assertion(value="")


def test_required_assertion_value_cannot_be_whitespace():
    with pytest.raises(ValidationError):
        _assertion(value="   ")


def test_optional_assertion_may_be_none():
    hyp = StructuredCausalHypothesis(
        affected_component=_assertion(value="checkout-service"), failure_mechanism=_assertion(),
        causal_consequence=_assertion(value="elevated 5xx error rate"), triggering_change_or_condition=None,
    )
    assert hyp.triggering_change_or_condition is None


def test_optional_assertion_cannot_be_populated_with_empty_value():
    with pytest.raises(ValidationError):
        StructuredCausalHypothesis(
            affected_component=_assertion(value="checkout-service"), failure_mechanism=_assertion(),
            causal_consequence=_assertion(value="elevated 5xx error rate"),
            triggering_change_or_condition=_assertion(value=""),
        )


def test_alternative_hypothesis_cannot_have_empty_value():
    with pytest.raises(ValidationError):
        StructuredCausalHypothesis(
            affected_component=_assertion(value="checkout-service"), failure_mechanism=_assertion(),
            causal_consequence=_assertion(value="elevated 5xx error rate"),
            alternative_hypotheses=[_assertion(value="  ")],
        )


def test_evidence_id_cannot_be_empty():
    with pytest.raises(ValidationError):
        EvidenceReference(evidence_id="", relationship="supports", rationale="x")


def test_evidence_id_cannot_be_whitespace():
    with pytest.raises(ValidationError):
        EvidenceReference(evidence_id="   ", relationship="supports", rationale="x")


def test_rationale_cannot_be_empty():
    with pytest.raises(ValidationError):
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="")


def test_unresolved_question_cannot_be_empty():
    with pytest.raises(ValidationError):
        StructuredCausalHypothesis(
            affected_component=_assertion(value="checkout-service"), failure_mechanism=_assertion(),
            causal_consequence=_assertion(value="elevated 5xx error rate"),
            unresolved_questions=[""],
        )


def test_strings_are_trimmed_canonically():
    assertion = _assertion(value="  checkout-service  ")
    assert assertion.value == "checkout-service"
    ref = EvidenceReference(evidence_id="  retrieval:chunk-1  ", relationship="supports", rationale="  matches runbook  ")
    assert ref.evidence_id == "retrieval:chunk-1"
    assert ref.rationale == "matches runbook"


# ---------------------------------------------------------------------------
# M7.4 final contract consistency closure, Item 4B: contract-version metadata.
# ---------------------------------------------------------------------------


def test_contract_metadata_serializes_and_deserializes():
    from app.agent.investigation.causal_schemas import StructuredCausalContractMetadata

    metadata = StructuredCausalContractMetadata(
        structured_causal_schema_version="ARGUS_STRUCTURED_CAUSAL_V2",
        grounding_contract_version="ARGUS_CAUSAL_GROUNDING_V2",
        evidence_id_schema_version="explicit_incident_namespace",
    )
    dumped = metadata.model_dump(mode="json")
    reloaded = StructuredCausalContractMetadata(**dumped)
    assert reloaded == metadata


def test_contract_metadata_survives_json_state_round_trip():
    import json

    from app.agent.investigation.causal_schemas import StructuredCausalContractMetadata

    metadata = StructuredCausalContractMetadata(
        structured_causal_schema_version="ARGUS_STRUCTURED_CAUSAL_V2",
        grounding_contract_version="ARGUS_CAUSAL_GROUNDING_V2",
        evidence_id_schema_version="explicit_incident_namespace",
    )
    state_fragment = {"structured_causal_contract_metadata": metadata.model_dump(mode="json")}
    round_tripped = json.loads(json.dumps(state_fragment))
    assert round_tripped == state_fragment


def test_contract_metadata_rejects_unknown_field():
    from app.agent.investigation.causal_schemas import StructuredCausalContractMetadata

    with pytest.raises(ValidationError):
        StructuredCausalContractMetadata(
            structured_causal_schema_version="ARGUS_STRUCTURED_CAUSAL_V2",
            grounding_contract_version="ARGUS_CAUSAL_GROUNDING_V2",
            evidence_id_schema_version="explicit_incident_namespace",
            unexpected_field="oops",
        )
