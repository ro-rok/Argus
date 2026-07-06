"""M7.4B: deterministic structural evidence-grounding checks. No LLM call
anywhere in this file."""

from app.agent.investigation.causal_grounding import collect_evidence_ids, validate_causal_grounding
from app.agent.investigation.causal_schemas import CausalAssertion, EvidenceReference, StructuredCausalHypothesis


def _hyp(**overrides) -> StructuredCausalHypothesis:
    base = dict(
        affected_component=CausalAssertion(value="checkout-service", evidence_references=[
            EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="matches runbook"),
        ]),
        failure_mechanism=CausalAssertion(value="null pointer on missing promo code", evidence_references=[
            EvidenceReference(evidence_id="tool:search_logs:obs-1", relationship="supports", rationale="log shows null deref"),
        ]),
        causal_consequence=CausalAssertion(value="elevated 5xx error rate", evidence_references=[
            EvidenceReference(evidence_id="tool:query_metrics:obs-2", relationship="supports", rationale="error rate spike"),
        ]),
    )
    base.update(overrides)
    return StructuredCausalHypothesis(**base)


AVAILABLE = {"retrieval:chunk-1", "tool:search_logs:obs-1", "tool:query_metrics:obs-2"}


def test_collect_evidence_ids_gathers_from_retrieved_chunks_and_evidence():
    state = {
        "retrieved_chunks": [{"doc_id": "chunk-1", "evidence_id": "retrieval:chunk-1"}, {"doc_id": "chunk-2", "evidence_id": "retrieval:chunk-2"}],
        "evidence": [{"tool": "search_logs", "evidence_id": "tool:search_logs:obs-1"}],
    }
    assert collect_evidence_ids(state) == {"retrieval:chunk-1", "retrieval:chunk-2", "tool:search_logs:obs-1"}


def test_collect_evidence_ids_empty_state():
    assert collect_evidence_ids({}) == set()


def test_fully_grounded_hypothesis_has_no_errors():
    assert validate_causal_grounding(_hyp(), available_evidence_ids=AVAILABLE, incident_id="INC-001") == []


def test_unknown_evidence_id_is_rejected():
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:does-not-exist", relationship="supports", rationale="x"),
    ]))
    errors = validate_causal_grounding(hyp, available_evidence_ids=AVAILABLE, incident_id="INC-001")
    assert any("unknown evidence_id" in e for e in errors)


def test_cross_incident_evidence_id_rejected_via_membership():
    """Evidence IDs from another incident/thread are inherently excluded --
    `available_evidence_ids` is always scoped to only this incident's own
    state, so a plausible-but-foreign ID fails the same unknown-ID check."""
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-from-a-different-incident", relationship="supports", rationale="x"),
    ]))
    errors = validate_causal_grounding(hyp, available_evidence_ids=AVAILABLE, incident_id="INC-001")
    assert any("unknown evidence_id" in e for e in errors)


def test_duplicate_reference_inside_one_assertion_is_rejected():
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="context", rationale="y"),
    ]))
    errors = validate_causal_grounding(hyp, available_evidence_ids=AVAILABLE, incident_id="INC-001")
    assert any("duplicate evidence reference" in e for e in errors)


def test_contradiction_only_reference_does_not_count_as_support():
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="contradicts", rationale="x"),
    ]))
    errors = validate_causal_grounding(hyp, available_evidence_ids=AVAILABLE, incident_id="INC-001")
    assert any("no supporting/context evidence reference" in e for e in errors)


def test_context_relationship_counts_as_support():
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[
        EvidenceReference(evidence_id="retrieval:chunk-1", relationship="context", rationale="x"),
    ]))
    errors = validate_causal_grounding(hyp, available_evidence_ids=AVAILABLE, incident_id="INC-001")
    assert errors == []


def test_populated_assertion_with_zero_references_is_rejected():
    hyp = _hyp(affected_component=CausalAssertion(value="checkout-service", evidence_references=[]))
    errors = validate_causal_grounding(hyp, available_evidence_ids=AVAILABLE, incident_id="INC-001")
    assert any("no supporting/context evidence reference" in e for e in errors)


def test_empty_optional_assertion_is_not_flagged():
    hyp = _hyp(triggering_change_or_condition=None)
    assert validate_causal_grounding(hyp, available_evidence_ids=AVAILABLE, incident_id="INC-001") == []


def test_alternative_hypotheses_are_also_validated():
    hyp = _hyp(alternative_hypotheses=[CausalAssertion(value="alternative cause", evidence_references=[])])
    errors = validate_causal_grounding(hyp, available_evidence_ids=AVAILABLE, incident_id="INC-001")
    assert any("alternative_hypotheses[0]" in e for e in errors)
