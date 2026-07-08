"""M8.8 Part A/C: offline tests for the additive Causal Contract V3 schema
(`causal_schemas.StructuredCausalHypothesisV3`). No LLM call anywhere in
this file. Confirms V3 removes the `affected_component` ambiguity M8.7's
REAL-INC-001 forensic report found, while V2 (`StructuredCausalHypothesis`)
remains completely unmodified."""

import pytest
from pydantic import ValidationError

from app.agent.investigation.causal_schemas import (
    STRUCTURED_CAUSAL_SCHEMA_VERSION,
    STRUCTURED_CAUSAL_SCHEMA_VERSION_V3,
    CausalAssertion,
    EvidenceReference,
    StructuredCausalHypothesis,
    StructuredCausalHypothesisV3,
    structured_causal_hypothesis_v3_to_dict,
)


def _assertion(value: str, evidence_id: str = "retrieval:chunk-1") -> CausalAssertion:
    return CausalAssertion(value=value, evidence_references=[EvidenceReference(evidence_id=evidence_id, relationship="supports", rationale="x")])


def test_schema_version_v3_is_distinct_from_v2():
    assert STRUCTURED_CAUSAL_SCHEMA_VERSION_V3 == "ARGUS_STRUCTURED_CAUSAL_V3"
    assert STRUCTURED_CAUSAL_SCHEMA_VERSION == "ARGUS_STRUCTURED_CAUSAL_V2"
    assert STRUCTURED_CAUSAL_SCHEMA_VERSION_V3 != STRUCTURED_CAUSAL_SCHEMA_VERSION


def test_v3_accepts_symptom_component_checkout_service_and_root_cause_component_payment_service():
    """The exact dependency-failure shape M8.7's REAL-INC-001 forensic report
    found the agent could not express under V2."""
    hypothesis = StructuredCausalHypothesisV3(
        symptom_component=_assertion("checkout-service"),
        root_cause_component=_assertion("payment-service"),
        failure_mechanism=_assertion("payment-service became unavailable"),
        causal_consequence=_assertion("checkout error rate spiked"),
    )
    assert hypothesis.symptom_component.value == "checkout-service"
    assert hypothesis.root_cause_component.value == "payment-service"


def test_v3_allows_symptom_and_root_cause_component_to_be_the_same_service():
    """Self-contained failure case (chaos-003-shaped: fault site == alert site)."""
    hypothesis = StructuredCausalHypothesisV3(
        symptom_component=_assertion("product-catalog-service"),
        root_cause_component=_assertion("product-catalog-service"),
        failure_mechanism=_assertion("CPU pressure"),
        causal_consequence=_assertion("elevated latency"),
    )
    assert hypothesis.symptom_component.value == hypothesis.root_cause_component.value == "product-catalog-service"


def test_v3_has_no_affected_component_field_at_all():
    """The ambiguous field V3 replaces must not exist on the LLM-facing
    schema -- the model cannot be offered it as an alternative to the two
    explicit fields (see the module docstring's M8.7 motivation)."""
    assert "affected_component" not in StructuredCausalHypothesisV3.model_fields


def test_v3_rejects_extra_fields_including_a_reintroduced_affected_component():
    with pytest.raises(ValidationError):
        StructuredCausalHypothesisV3(
            symptom_component=_assertion("checkout-service"),
            root_cause_component=_assertion("payment-service"),
            failure_mechanism=_assertion("x"),
            causal_consequence=_assertion("y"),
            affected_component=_assertion("checkout-service"),
        )


def test_v3_required_fields_are_symptom_root_cause_failure_mechanism_causal_consequence():
    with pytest.raises(ValidationError):
        StructuredCausalHypothesisV3(root_cause_component=_assertion("payment-service"), failure_mechanism=_assertion("x"), causal_consequence=_assertion("y"))
    with pytest.raises(ValidationError):
        StructuredCausalHypothesisV3(symptom_component=_assertion("checkout-service"), failure_mechanism=_assertion("x"), causal_consequence=_assertion("y"))


def test_v3_dependency_or_resource_and_triggering_change_remain_optional():
    hypothesis = StructuredCausalHypothesisV3(
        symptom_component=_assertion("checkout-service"),
        root_cause_component=_assertion("payment-service"),
        failure_mechanism=_assertion("x"),
        causal_consequence=_assertion("y"),
    )
    assert hypothesis.dependency_or_resource is None
    assert hypothesis.triggering_change_or_condition is None


def test_field_descriptions_state_symptom_vs_root_cause_distinctly():
    symptom_description = StructuredCausalHypothesisV3.model_fields["symptom_component"].description
    root_cause_description = StructuredCausalHypothesisV3.model_fields["root_cause_component"].description
    assert "raised the alert" in symptom_description or "user-visible" in symptom_description
    assert "actual failed" in root_cause_description or "degraded cause" in root_cause_description
    assert symptom_description != root_cause_description


def test_field_description_instructs_not_placing_alerting_service_in_root_cause_unless_actually_failed():
    description = StructuredCausalHypothesisV3.model_fields["root_cause_component"].description
    assert "Do NOT place the" in description


# ---------------------------------------------------------------------------
# Backward-compatible legacy alias
# ---------------------------------------------------------------------------


def test_legacy_affected_component_alias_mirrors_root_cause_component():
    hypothesis = StructuredCausalHypothesisV3(
        symptom_component=_assertion("checkout-service"),
        root_cause_component=_assertion("payment-service", evidence_id="tool:x:obs-0"),
        failure_mechanism=_assertion("x"),
        causal_consequence=_assertion("y"),
    )
    dumped = structured_causal_hypothesis_v3_to_dict(hypothesis)
    assert dumped["affected_component"] == dumped["root_cause_component"]
    assert dumped["affected_component"]["value"] == "payment-service"


def test_legacy_alias_is_never_checkout_service_for_chaos_001_shaped_answer():
    """Direct regression lock for the M8.7 finding: a correctly-answered V3
    hypothesis must expose the CORRECTED value through the legacy alias, not
    the ambiguous historical answer."""
    hypothesis = StructuredCausalHypothesisV3(
        symptom_component=_assertion("checkout-service"),
        root_cause_component=_assertion("payment-service"),
        failure_mechanism=_assertion("payment-service unavailable, connection refused"),
        causal_consequence=_assertion("checkout error rate exceeded 20%"),
    )
    dumped = structured_causal_hypothesis_v3_to_dict(hypothesis)
    assert dumped["affected_component"]["value"] == "payment-service"
    assert dumped["affected_component"]["value"] != "checkout-service"


# ---------------------------------------------------------------------------
# V2 remains completely unmodified
# ---------------------------------------------------------------------------


def test_v2_schema_still_has_the_original_ambiguous_affected_component_field():
    """Confirms V2 was not touched by the V3 addition -- historical records
    remain interpretable exactly as before."""
    assert "affected_component" in StructuredCausalHypothesis.model_fields
    assert "symptom_component" not in StructuredCausalHypothesis.model_fields
    assert "root_cause_component" not in StructuredCausalHypothesis.model_fields


def test_v2_hypothesis_still_constructs_exactly_as_before():
    hypothesis = StructuredCausalHypothesis(
        affected_component=_assertion("checkout-service"),
        failure_mechanism=_assertion("x"),
        causal_consequence=_assertion("y"),
    )
    assert hypothesis.affected_component.value == "checkout-service"
