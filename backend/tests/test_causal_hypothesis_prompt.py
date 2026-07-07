"""M7.4 final contract consistency closure, Item 1: the structured-causal
generation prompt (`nodes.build_causal_hypothesis_prompt`) must agree with
the strict `ARGUS_CAUSAL_GROUNDING_V2` validator (`causal_grounding.py`) --
a populated primary assertion requires an explicit "supports" reference;
"context" alone can never ground one. No LLM call anywhere in this file --
`build_causal_hypothesis_prompt` is a pure string-building function."""

from app.agent.investigation.nodes import build_causal_hypothesis_prompt

PROMPT = build_causal_hypothesis_prompt("Propose the root cause.", {"retrieval:chunk-1", "incident:INC-001:tool:search_logs:obs-1"})


def test_prompt_requires_supports_for_primary_assertions():
    assert 'relationship is "supports"' in PROMPT


def test_prompt_does_not_state_context_alone_grounds_a_primary_field():
    """The historical defect: the prompt used to say a populated field may
    cite either "supports" or "context" -- that phrasing must be gone."""
    assert '"supports" or "context"' not in PROMPT


def test_prompt_states_context_cannot_ground_by_itself():
    assert "cannot ground the field by itself" in PROMPT


def test_prompt_states_contradicts_never_counts_as_support_for_primary_field():
    assert "never counts as" in PROMPT
    assert "support for a primary field" in PROMPT


def test_prompt_instructs_omitting_unsupported_optional_fields():
    assert "omit a field entirely" in PROMPT
    assert "do not include it with an empty value" in PROMPT


def test_prompt_forbids_inventing_evidence_ids():
    assert "Never invent an evidence ID" in PROMPT
    assert "never invent new ones" in PROMPT


def test_prompt_names_exact_evidence_ids_to_use():
    assert "Use only the exact evidence IDs listed above" in PROMPT


def test_prompt_states_alternative_hypothesis_rule():
    assert "Each alternative hypothesis must cite at least one known evidence reference" in PROMPT
    assert "explains why that alternative was deprioritized" in PROMPT


def test_prompt_lists_the_five_primary_fields_by_name():
    for field_name in ("affected_component", "failure_mechanism", "triggering_change_or_condition", "dependency_or_resource", "causal_consequence"):
        assert field_name in PROMPT


def test_prompt_wording_agrees_with_validator_behavior():
    """Cross-check: the prompt's stated rule (supports required for primary
    fields; context/contradicts alone insufficient) must match what
    `validate_causal_grounding` actually enforces."""
    from app.agent.investigation.causal_grounding import validate_causal_grounding
    from app.agent.investigation.causal_schemas import CausalAssertion, EvidenceReference, StructuredCausalHypothesis
    from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V2

    context_only = StructuredCausalHypothesis(
        affected_component=CausalAssertion(value="checkout-service", evidence_references=[
            EvidenceReference(evidence_id="retrieval:chunk-1", relationship="context", rationale="x"),
        ]),
        failure_mechanism=CausalAssertion(value="x", evidence_references=[
            EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
        ]),
        causal_consequence=CausalAssertion(value="y", evidence_references=[
            EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
        ]),
    )
    errors = validate_causal_grounding(
        context_only, available_evidence_ids={"retrieval:chunk-1"}, incident_id="INC-001", evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2,
    )
    assert any("requires at least one 'supports'" in e for e in errors), (
        "prompt claims context cannot ground a primary field by itself, but the validator disagreed"
    )
