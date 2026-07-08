"""M8.8 Part A/C: offline tests for `validate_causal_grounding_v3()` --
the additive V3 grounding validator. Confirms it enforces the IDENTICAL
ARGUS_CAUSAL_GROUNDING_V2 rule as `validate_causal_grounding()` (V2,
completely unmodified), applied to the new symptom_component/root_cause_
component field set."""

from app.agent.investigation.causal_grounding import (
    GROUNDING_CONTRACT_VERSION,
    _PRIMARY_ASSERTION_FIELDS,
    _V3_PRIMARY_ASSERTION_FIELDS,
    validate_causal_grounding_v3,
)
from app.agent.investigation.causal_schemas import CausalAssertion, EvidenceReference, StructuredCausalHypothesisV3
from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V2


def _grounded_assertion(value: str, evidence_id: str = "retrieval:chunk-1") -> CausalAssertion:
    return CausalAssertion(value=value, evidence_references=[EvidenceReference(evidence_id=evidence_id, relationship="supports", rationale="x")])


def test_grounding_contract_version_is_unchanged_by_the_v3_addition():
    """Same rule, not a new one -- see validate_causal_grounding_v3()'s
    docstring. No new grounding-contract-version constant was introduced."""
    assert GROUNDING_CONTRACT_VERSION == "ARGUS_CAUSAL_GROUNDING_V2"


def test_v2_primary_assertion_fields_tuple_is_unchanged():
    """Regression lock: the V3 addition must never have mutated the V2
    field-name tuple in place."""
    assert _PRIMARY_ASSERTION_FIELDS == (
        "affected_component",
        "failure_mechanism",
        "triggering_change_or_condition",
        "dependency_or_resource",
        "causal_consequence",
    )


def test_v3_primary_assertion_fields_tuple_uses_symptom_and_root_cause_component():
    assert "symptom_component" in _V3_PRIMARY_ASSERTION_FIELDS
    assert "root_cause_component" in _V3_PRIMARY_ASSERTION_FIELDS
    assert "affected_component" not in _V3_PRIMARY_ASSERTION_FIELDS


def test_fully_grounded_v3_hypothesis_has_no_errors():
    hypothesis = StructuredCausalHypothesisV3(
        symptom_component=_grounded_assertion("checkout-service"),
        root_cause_component=_grounded_assertion("payment-service"),
        failure_mechanism=_grounded_assertion("x"),
        causal_consequence=_grounded_assertion("y"),
    )
    errors = validate_causal_grounding_v3(
        hypothesis, available_evidence_ids={"retrieval:chunk-1"}, incident_id="INC-001", evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2
    )
    assert errors == []


def test_context_only_reference_does_not_ground_symptom_or_root_cause_component():
    """Identical rule to V2: a context-only reference can never ground a
    primary field by itself."""
    hypothesis = StructuredCausalHypothesisV3(
        symptom_component=CausalAssertion(value="checkout-service", evidence_references=[
            EvidenceReference(evidence_id="retrieval:chunk-1", relationship="context", rationale="x"),
        ]),
        root_cause_component=_grounded_assertion("payment-service"),
        failure_mechanism=_grounded_assertion("x"),
        causal_consequence=_grounded_assertion("y"),
    )
    errors = validate_causal_grounding_v3(
        hypothesis, available_evidence_ids={"retrieval:chunk-1"}, incident_id="INC-001", evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2
    )
    assert any("symptom_component" in e and "requires at least one 'supports'" in e for e in errors)


def test_unknown_evidence_id_produces_an_error_same_as_v2():
    hypothesis = StructuredCausalHypothesisV3(
        symptom_component=_grounded_assertion("checkout-service", evidence_id="retrieval:not-available"),
        root_cause_component=_grounded_assertion("payment-service"),
        failure_mechanism=_grounded_assertion("x"),
        causal_consequence=_grounded_assertion("y"),
    )
    errors = validate_causal_grounding_v3(
        hypothesis, available_evidence_ids={"retrieval:chunk-1"}, incident_id="INC-001", evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2
    )
    assert any("unknown evidence_id" in e for e in errors)


def test_foreign_incident_evidence_id_is_rejected_same_as_v2():
    hypothesis = StructuredCausalHypothesisV3(
        symptom_component=_grounded_assertion("checkout-service", evidence_id="incident:OTHER-INC:tool:search_logs:obs-0"),
        root_cause_component=_grounded_assertion("payment-service"),
        failure_mechanism=_grounded_assertion("x"),
        causal_consequence=_grounded_assertion("y"),
    )
    errors = validate_causal_grounding_v3(
        hypothesis,
        available_evidence_ids={"incident:OTHER-INC:tool:search_logs:obs-0"},
        incident_id="INC-001",
        evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2,
    )
    assert any("different incident" in e for e in errors)


def test_alternative_hypothesis_rule_is_identical_to_v2_contradicts_only_is_valid():
    hypothesis = StructuredCausalHypothesisV3(
        symptom_component=_grounded_assertion("checkout-service"),
        root_cause_component=_grounded_assertion("payment-service"),
        failure_mechanism=_grounded_assertion("x"),
        causal_consequence=_grounded_assertion("y"),
        alternative_hypotheses=[
            CausalAssertion(value="DB connection pool exhaustion", evidence_references=[
                EvidenceReference(evidence_id="retrieval:chunk-1", relationship="contradicts", rationale="no such errors found"),
            ]),
        ],
    )
    errors = validate_causal_grounding_v3(
        hypothesis, available_evidence_ids={"retrieval:chunk-1"}, incident_id="INC-001", evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2
    )
    assert errors == []
