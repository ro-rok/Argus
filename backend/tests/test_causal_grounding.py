"""M7.4B (+ M7.4 final correctness closure, Item 1; M7.4 final contract
consistency closure, Items 2-3): deterministic structural evidence-grounding
checks under the strict `ARGUS_CAUSAL_GROUNDING_V2` contract, fail-closed
evidence-ID validation, and the frozen any-relationship alternative-hypothesis
rule. No LLM call anywhere in this file."""

from app.agent.investigation.causal_grounding import (
    GROUNDING_CONTRACT_VERSION,
    collect_evidence_ids,
    validate_causal_grounding,
)
from app.agent.investigation.causal_schemas import CausalAssertion, EvidenceReference, StructuredCausalHypothesis
from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V1, EVIDENCE_ID_SCHEMA_V2


def _hyp(**overrides) -> StructuredCausalHypothesis:
    base = dict(
        affected_component=CausalAssertion(value="checkout-service", evidence_references=[
            EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="matches runbook"),
        ]),
        failure_mechanism=CausalAssertion(value="null pointer on missing promo code", evidence_references=[
            EvidenceReference(evidence_id="incident:INC-001:tool:search_logs:obs-1", relationship="supports", rationale="log shows null deref"),
        ]),
        causal_consequence=CausalAssertion(value="elevated 5xx error rate", evidence_references=[
            EvidenceReference(evidence_id="incident:INC-001:tool:query_metrics:obs-2", relationship="supports", rationale="error rate spike"),
        ]),
    )
    base.update(overrides)
    return StructuredCausalHypothesis(**base)


AVAILABLE = {"retrieval:chunk-1", "incident:INC-001:tool:search_logs:obs-1", "incident:INC-001:tool:query_metrics:obs-2"}


def _validate(hyp, *, available_evidence_ids=AVAILABLE, incident_id="INC-001", evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2):
    return validate_causal_grounding(
        hyp, available_evidence_ids=available_evidence_ids, incident_id=incident_id, evidence_id_schema_version=evidence_id_schema_version,
    )


def test_grounding_contract_version_is_v2():
    assert GROUNDING_CONTRACT_VERSION == "ARGUS_CAUSAL_GROUNDING_V2"


def test_collect_evidence_ids_gathers_from_retrieved_chunks_and_evidence():
    state = {
        "retrieved_chunks": [{"doc_id": "chunk-1", "evidence_id": "retrieval:chunk-1"}, {"doc_id": "chunk-2", "evidence_id": "retrieval:chunk-2"}],
        "evidence": [{"tool": "search_logs", "evidence_id": "incident:INC-001:tool:search_logs:obs-1"}],
    }
    assert collect_evidence_ids(state) == {"retrieval:chunk-1", "retrieval:chunk-2", "incident:INC-001:tool:search_logs:obs-1"}


def test_collect_evidence_ids_empty_state():
    assert collect_evidence_ids({}) == set()


def test_fully_grounded_hypothesis_has_no_errors():
    assert _validate(_hyp()) == []


# ---------------------------------------------------------------------------
# Strict grounding: primary fields require an actual "supports" reference.
# ---------------------------------------------------------------------------


def test_supports_reference_grounds_a_primary_assertion():
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
    ]))
    assert _validate(hyp) == []


def test_context_only_primary_assertion_fails_grounding():
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="context", rationale="x"),
    ]))
    errors = _validate(hyp)
    assert any("requires at least one 'supports'" in e for e in errors)


def test_contradicts_only_primary_assertion_fails_grounding():
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="contradicts", rationale="x"),
    ]))
    errors = _validate(hyp)
    assert any("requires at least one 'supports'" in e for e in errors)


def test_context_plus_supports_passes():
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
        EvidenceReference(evidence_id="incident:INC-001:tool:search_logs:obs-1", relationship="context", rationale="y"),
    ]))
    assert _validate(hyp) == []


def test_populated_primary_assertion_with_zero_references_fails():
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[]))
    errors = _validate(hyp)
    assert any("requires at least one 'supports'" in e for e in errors)


def test_each_primary_field_is_checked_independently():
    """Breaking only the failure_mechanism field's grounding must not affect
    the other two required fields' independent pass/fail status -- proven by
    checking the error message names exactly the broken field."""
    hyp = _hyp(failure_mechanism=CausalAssertion(value="null pointer on missing promo code", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="context", rationale="x"),
    ]))
    errors = _validate(hyp)
    assert len(errors) == 1
    assert "failure_mechanism" in errors[0]


def test_absent_optional_field_is_allowed():
    hyp = _hyp(triggering_change_or_condition=None, dependency_or_resource=None)
    assert _validate(hyp) == []


def test_populated_optional_field_without_supports_fails():
    hyp = _hyp(dependency_or_resource=CausalAssertion(value="shared Redis instance", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="context", rationale="x"),
    ]))
    errors = _validate(hyp)
    assert any("dependency_or_resource" in e and "requires at least one 'supports'" in e for e in errors)


# ---------------------------------------------------------------------------
# Structural checks: membership, duplicates.
# ---------------------------------------------------------------------------


def test_unknown_evidence_id_is_rejected():
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:does-not-exist", relationship="supports", rationale="x"),
    ]))
    errors = _validate(hyp)
    assert any("unknown evidence_id" in e for e in errors)


def test_cross_incident_evidence_id_rejected_via_membership():
    """A retrieval-shaped ID from another incident/thread is inherently
    excluded -- `available_evidence_ids` is always scoped to only this
    incident's own state, so a plausible-but-foreign ID fails the same
    unknown-ID check (retrieval IDs carry no incident namespace to check
    structurally, so membership is the only gate for them)."""
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-from-a-different-incident", relationship="supports", rationale="x"),
    ]))
    errors = _validate(hyp)
    assert any("unknown evidence_id" in e for e in errors)


def test_foreign_incident_namespaced_tool_id_rejected_even_if_present_in_available_ids():
    """A V2 tool evidence ID whose parsed incident_id disagrees with the
    current incident is rejected explicitly, even in the (should-never-
    happen) case that it was somehow present in available_evidence_ids."""
    available = AVAILABLE | {"incident:INC-999:tool:search_logs:obs-0"}
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="incident:INC-999:tool:search_logs:obs-0", relationship="supports", rationale="x"),
    ]))
    errors = _validate(hyp, available_evidence_ids=available)
    assert any("different incident" in e for e in errors)


def test_malformed_id_present_in_available_evidence_ids_still_fails():
    """Shape/schema validation runs before inventory membership -- a
    malformed ID never becomes valid merely by being present in
    `available_evidence_ids`."""
    available = AVAILABLE | {"incident:INC-001:tool:search_logs:obs-abc"}
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="incident:INC-001:tool:search_logs:obs-abc", relationship="supports", rationale="x"),
    ]))
    errors = _validate(hyp, available_evidence_ids=available)
    assert any("empty or malformed evidence_id" in e for e in errors)


def test_unknown_prefix_present_in_available_evidence_ids_still_fails():
    available = AVAILABLE | {"carrier_pigeon:abc"}
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="carrier_pigeon:abc", relationship="supports", rationale="x"),
    ]))
    errors = _validate(hyp, available_evidence_ids=available)
    assert any("empty or malformed evidence_id" in e for e in errors)


def test_v1_tool_id_rejected_under_v2_only_schema_even_if_available():
    available = AVAILABLE | {"tool:search_logs:obs-9"}
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="tool:search_logs:obs-9", relationship="supports", rationale="x"),
    ]))
    errors = _validate(hyp, available_evidence_ids=available, evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2)
    assert any("empty or malformed evidence_id" in e for e in errors)


def test_v1_tool_id_accepted_under_explicit_v1_compatibility_mode():
    available = {"tool:search_logs:obs-9"}
    hyp = _hyp(
        affected_component=CausalAssertion(value="checkout-service", evidence_references=[
            EvidenceReference(evidence_id="tool:search_logs:obs-9", relationship="supports", rationale="x"),
        ]),
        failure_mechanism=CausalAssertion(value="checkout-service", evidence_references=[
            EvidenceReference(evidence_id="tool:search_logs:obs-9", relationship="supports", rationale="x"),
        ]),
        causal_consequence=CausalAssertion(value="checkout-service", evidence_references=[
            EvidenceReference(evidence_id="tool:search_logs:obs-9", relationship="supports", rationale="x"),
        ]),
    )
    errors = _validate(hyp, available_evidence_ids=available, evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V1)
    assert errors == []


def test_duplicate_reference_inside_one_assertion_is_rejected():
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="context", rationale="y"),
    ]))
    errors = _validate(hyp)
    assert any("duplicate evidence reference" in e for e in errors)


def test_duplicate_supports_reference_fails():
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="y"),
    ]))
    errors = _validate(hyp)
    assert any("duplicate evidence reference" in e for e in errors)


# ---------------------------------------------------------------------------
# Alternative hypotheses: frozen any-relationship rule.
# ---------------------------------------------------------------------------


def test_alternative_hypothesis_supports_only_passes():
    hyp = _hyp(alternative_hypotheses=[CausalAssertion(value="alternative cause", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
    ])])
    assert _validate(hyp) == []


def test_alternative_hypothesis_context_only_passes():
    hyp = _hyp(alternative_hypotheses=[CausalAssertion(value="alternative cause", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="context", rationale="x"),
    ])])
    assert _validate(hyp) == []


def test_alternative_hypothesis_contradicts_only_passes():
    """Frozen rule: a contradiction-only alternative is structurally
    traceable -- the contradictory evidence explains why the alternative was
    deprioritized, it is not reinterpreted as support for it."""
    hyp = _hyp(alternative_hypotheses=[CausalAssertion(value="alternative cause", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="contradicts", rationale="ruled out by this evidence"),
    ])])
    assert _validate(hyp) == []


def test_alternative_hypotheses_with_zero_references_rejected():
    hyp = _hyp(alternative_hypotheses=[CausalAssertion(value="alternative cause", evidence_references=[])])
    errors = _validate(hyp)
    assert any("alternative_hypotheses[0]" in e for e in errors)


def test_alternative_hypothesis_unknown_contradiction_reference_fails():
    hyp = _hyp(alternative_hypotheses=[CausalAssertion(value="alternative cause", evidence_references=[
        EvidenceReference(evidence_id="retrieval:does-not-exist", relationship="contradicts", rationale="x"),
    ])])
    errors = _validate(hyp)
    assert any("alternative_hypotheses[0]" in e and "unknown evidence_id" in e for e in errors)


def test_alternative_hypothesis_foreign_incident_reference_fails():
    hyp = _hyp(alternative_hypotheses=[CausalAssertion(value="alternative cause", evidence_references=[
        EvidenceReference(evidence_id="incident:INC-999:tool:search_logs:obs-0", relationship="contradicts", rationale="x"),
    ])])
    available = AVAILABLE | {"incident:INC-999:tool:search_logs:obs-0"}
    errors = _validate(hyp, available_evidence_ids=available)
    assert any("alternative_hypotheses[0]" in e and "different incident" in e for e in errors)


def test_alternative_hypothesis_duplicate_reference_fails():
    hyp = _hyp(alternative_hypotheses=[CausalAssertion(value="alternative cause", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="contradicts", rationale="x"),
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="context", rationale="y"),
    ])])
    errors = _validate(hyp)
    assert any("alternative_hypotheses[0]" in e and "duplicate evidence reference" in e for e in errors)


def test_primary_assertion_with_contradiction_only_reference_still_fails():
    """The frozen any-relationship rule applies only to alternatives -- a
    primary assertion with only a `contradicts` reference must still fail
    (already covered by test_contradicts_only_primary_assertion_fails_grounding,
    restated here explicitly next to the alternative-hypothesis tests for
    the freeze/contrast)."""
    hyp = _hyp(causal_consequence=CausalAssertion(value="elevated 5xx error rate", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="contradicts", rationale="x"),
    ]))
    errors = _validate(hyp)
    assert any("causal_consequence" in e and "requires at least one 'supports'" in e for e in errors)


# ---------------------------------------------------------------------------
# Production vs. adapter agreement.
#
# HISTORICAL-FREEZE closure: `evaluations.causal_adapter` (V1) no longer
# re-runs this production validator at all -- it re-runs the frozen
# `evaluations.causal_adapter_v1_contract` historical rule instead, so V1's
# own regrounding behavior is exercised in
# `test_evaluation_causal_adapter_v1_contract.py`, not here. Only
# `evaluations.causal_adapter_v2` (ARGUS_CAUSAL_ADAPTER_V2) still
# re-imports and re-runs this exact function.
# ---------------------------------------------------------------------------


def _v2_record(hypothesis, **overrides):
    from evaluations.schemas import IncidentEvaluationRecord

    base = dict(
        evaluator_version="TEST_V2", evaluation_run_id="test-run", incident_id="INC-001", service="checkout-service",
        expected_root_cause_label="x", predicted_root_cause_label="unresolved", root_cause_normalization_provenance="unresolved",
        decision_status="no_action_reported", evaluation_errors=[],
        structured_causal_hypothesis=hypothesis.model_dump(mode="json"), structured_causal_status="ok",
        evidence_ids=sorted(AVAILABLE),
        structured_causal_contract_metadata={
            "structured_causal_schema_version": "ARGUS_STRUCTURED_CAUSAL_V2",
            "grounding_contract_version": GROUNDING_CONTRACT_VERSION,
            "evidence_id_schema_version": EVIDENCE_ID_SCHEMA_V2,
        },
    )
    base.update(overrides)
    return IncidentEvaluationRecord(**base)


def test_production_validator_and_v2_adapter_independently_reach_the_same_result():
    """`evaluations.causal_adapter_v2` re-imports and re-runs this exact
    function -- it must reach byte-identical results to a direct call,
    proving it never trusts a cached/production-reported status instead of
    actually re-validating."""
    from evaluations.causal_adapter_v2 import map_to_v2_label

    grounded = _hyp()
    record = _v2_record(grounded)
    direct_errors = _validate(grounded, evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2)
    adapter_result = map_to_v2_label(record)
    assert direct_errors == []
    assert adapter_result.grounding_valid is True


def test_v2_adapter_does_not_merely_trust_production_status():
    """A record whose production `structured_causal_status` claims "ok" but
    whose actual hypothesis is not (context-only primary field, invalid
    under strict V2) must be re-flagged as ungrounded by the adapter, not
    passed through blindly."""
    from evaluations.causal_adapter_v2 import map_to_v2_label

    context_only = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="context", rationale="x"),
    ]))
    record = _v2_record(context_only, structured_causal_status="ok")
    adapter_result = map_to_v2_label(record)
    assert adapter_result.grounding_valid is False
