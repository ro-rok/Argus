"""M8.8 Part A/C: offline tests for the M8.8 Causal Contract V3 prompt
(`nodes.build_causal_hypothesis_prompt_v3`). No LLM call anywhere in this
file -- pure string-building function, mirroring test_causal_hypothesis_
prompt.py's approach for the V2 prompt (which remains completely untouched
and is tested unmodified by that file)."""

from app.agent.investigation.nodes import build_causal_hypothesis_prompt, build_causal_hypothesis_prompt_v3

PROMPT_V3 = build_causal_hypothesis_prompt_v3("Propose the root cause.", {"retrieval:chunk-1", "incident:INC-001:tool:search_logs:obs-1"})


def test_v3_prompt_defines_symptom_component():
    assert "symptom_component" in PROMPT_V3
    assert "raised the alert" in PROMPT_V3 or "user-visible symptoms" in PROMPT_V3


def test_v3_prompt_defines_root_cause_component():
    assert "root_cause_component" in PROMPT_V3
    assert "actual" in PROMPT_V3 and "failed" in PROMPT_V3


def _normalize_whitespace(text: str) -> str:
    return " ".join(text.split())


def test_v3_prompt_defines_the_two_fields_distinctly_not_as_synonyms():
    symptom_index = PROMPT_V3.index("symptom_component:")
    root_cause_index = PROMPT_V3.index("root_cause_component:")
    symptom_definition = _normalize_whitespace(PROMPT_V3[symptom_index:root_cause_index])
    root_cause_definition = _normalize_whitespace(PROMPT_V3[root_cause_index : root_cause_index + 400])
    assert symptom_definition != root_cause_definition
    assert "may or may not be the service that actually failed" in symptom_definition
    assert "Do NOT place the alerting/symptom service here" in root_cause_definition


def test_v3_prompt_instructs_avoiding_overloading_either_field():
    assert "do not conflate them" in PROMPT_V3
    assert "do not overload" in PROMPT_V3


def test_v3_prompt_includes_a_dependency_failure_example():
    assert "Example (dependency failure)" in PROMPT_V3
    assert "symptom_component=checkout-service" in PROMPT_V3
    assert "root_cause_component=payment-service" in PROMPT_V3


def test_v3_prompt_includes_a_self_contained_failure_example():
    assert "Example (self-contained failure)" in PROMPT_V3
    assert "the SAME service" in PROMPT_V3


def test_v3_prompt_never_mentions_the_ambiguous_affected_component_field():
    assert "affected_component" not in PROMPT_V3


def test_v3_prompt_preserves_evidence_reference_requirements_verbatim():
    """Same grounding-instruction wording as V2 -- grounding semantics are
    unchanged, only the causal field ontology is clarified."""
    assert 'relationship is "supports"' in PROMPT_V3
    assert "cannot ground the field by itself" in PROMPT_V3
    assert "never counts as" in PROMPT_V3
    assert "support for a primary field" in PROMPT_V3
    assert "Each alternative hypothesis must cite at least one known evidence reference" in PROMPT_V3
    assert "Never invent an evidence ID" in PROMPT_V3
    assert "Use only the exact evidence IDs listed above" in PROMPT_V3


def test_v3_prompt_lists_required_and_optional_fields():
    assert "symptom_component, root_cause_component, failure_mechanism, and causal_consequence are" in PROMPT_V3
    assert "triggering_change_or_condition and dependency_or_resource are optional" in PROMPT_V3


def test_v3_prompt_wording_agrees_with_v3_validator_behavior():
    from app.agent.investigation.causal_grounding import validate_causal_grounding_v3
    from app.agent.investigation.causal_schemas import CausalAssertion, EvidenceReference, StructuredCausalHypothesisV3
    from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V2

    context_only = StructuredCausalHypothesisV3(
        symptom_component=CausalAssertion(value="checkout-service", evidence_references=[
            EvidenceReference(evidence_id="retrieval:chunk-1", relationship="context", rationale="x"),
        ]),
        root_cause_component=CausalAssertion(value="payment-service", evidence_references=[
            EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
        ]),
        failure_mechanism=CausalAssertion(value="x", evidence_references=[
            EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
        ]),
        causal_consequence=CausalAssertion(value="y", evidence_references=[
            EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
        ]),
    )
    errors = validate_causal_grounding_v3(
        context_only, available_evidence_ids={"retrieval:chunk-1"}, incident_id="INC-001", evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2,
    )
    assert any("requires at least one 'supports'" in e for e in errors)


def test_v2_prompt_is_unaffected_by_the_v3_addition():
    """Regression lock -- build_causal_hypothesis_prompt (V2) still produces
    the exact historical wording, still names affected_component."""
    prompt_v2 = build_causal_hypothesis_prompt("Propose the root cause.", {"retrieval:chunk-1"})
    assert "affected_component" in prompt_v2
    assert "symptom_component" not in prompt_v2
    assert "root_cause_component" not in prompt_v2
