"""M7.4C: `evaluations.causal_adapter` -- deterministic, evaluation-only
mapping from a production `StructuredCausalHypothesis` to the frozen V1 label
space. No live provider call anywhere in this file.
"""

import pytest

from evaluations.causal_adapter import ADAPTER_RULES_VERSION, adapter_rules_sha256, map_to_v1_label
from evaluations.schemas import IncidentEvaluationRecord

# The real, frozen INC-001 exact label + its required_groups from
# root_cause_normalization_rules_v1.json: "promo" + "null pointer" (see
# ARGUS_E2E_EVALUATION_V1.md's adversarial-verification section).
INC_001_LABEL = "checkout_promo_code_null_pointer_deploy"


def _record(**overrides) -> IncidentEvaluationRecord:
    base = dict(
        evaluator_version="ARGUS_E2E_CAUSAL_COMPARISON_V1", evaluation_run_id="test-run", incident_id="INC-001",
        service="checkout-service", expected_root_cause_label=INC_001_LABEL,
        predicted_root_cause_label="unresolved", root_cause_normalization_provenance="unresolved",
        decision_status="no_action_reported", evaluation_errors=[],
    )
    base.update(overrides)
    return IncidentEvaluationRecord(**base)


def _hypothesis(**field_overrides) -> dict:
    base = {
        "affected_component": {"value": "checkout-service", "evidence_references": [
            {"evidence_id": "retrieval:chunk-1", "relationship": "supports", "rationale": "x"}
        ], "uncertainty": None},
        "failure_mechanism": {"value": "promo code null pointer during checkout", "evidence_references": [
            {"evidence_id": "tool:search_logs:obs-0", "relationship": "supports", "rationale": "x"}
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


def test_missing_structured_hypothesis_returns_unresolved():
    result = map_to_v1_label(_record(structured_causal_hypothesis=None))
    assert result.predicted_root_cause_label == "unresolved"
    assert result.provenance == "unresolved"
    assert result.grounding_valid is False
    assert result.matched_semantic_fields == []


def test_fully_grounded_matching_hypothesis_resolves_structured_exact():
    record = _record(structured_causal_hypothesis=_hypothesis(), evidence_ids=["retrieval:chunk-1", "tool:search_logs:obs-0"])
    result = map_to_v1_label(record)
    assert result.predicted_root_cause_label == INC_001_LABEL
    assert result.provenance == "structured_exact"
    assert result.grounding_valid is True
    assert set(result.matched_semantic_fields) == {"component", "mechanism", "consequence"}
    assert set(result.missing_semantic_fields) == {"trigger", "dependency"}


def test_partial_hypothesis_missing_required_concept_is_unresolved_not_wrongly_labeled():
    """Only naming the component, not the null-pointer mechanism, must not
    resolve to INC-001's exact label -- same fail-closed strictness as the
    frozen V1 normalizer itself."""
    partial = _hypothesis(failure_mechanism={"value": "a checkout regression", "evidence_references": [
        {"evidence_id": "tool:search_logs:obs-0", "relationship": "supports", "rationale": "x"}
    ], "uncertainty": None})
    record = _record(structured_causal_hypothesis=partial, evidence_ids=["retrieval:chunk-1", "tool:search_logs:obs-0"])
    result = map_to_v1_label(record)
    assert result.predicted_root_cause_label == "unresolved"


def test_grounding_invalid_when_evidence_ids_unknown_to_the_record():
    """The adapter independently re-verifies grounding -- it must not just
    trust a (possibly stale/wrong) structured_causal_status field."""
    record = _record(
        structured_causal_hypothesis=_hypothesis(), evidence_ids=[],  # record claims NO evidence was ever available
        structured_causal_status="ok",  # even though production claimed "ok"
    )
    result = map_to_v1_label(record)
    assert result.grounding_valid is False


def test_adapter_never_reads_raw_hypothesis_text():
    """A record whose raw_hypothesis_text contains the exact label phrase but
    whose structured hypothesis is absent must still resolve unresolved --
    proving the adapter never falls back to free text."""
    record = _record(
        structured_causal_hypothesis=None,
        raw_hypothesis_text="This is definitely the checkout promo code null pointer deploy regression.",
    )
    result = map_to_v1_label(record)
    assert result.predicted_root_cause_label == "unresolved"


def test_adapter_is_deterministic_same_input_twice():
    record = _record(structured_causal_hypothesis=_hypothesis(), evidence_ids=["retrieval:chunk-1", "tool:search_logs:obs-0"])
    first = map_to_v1_label(record)
    second = map_to_v1_label(record)
    assert first == second


def test_ambiguous_when_multiple_labels_match():
    """Reuses the frozen normalizer's own fail-closed ambiguity behavior --
    a generic phrase matching multiple exact labels' required_groups
    resolves 'ambiguous', not an arbitrary pick."""
    generic = _hypothesis(
        failure_mechanism={"value": "resource exhaustion under heavy load", "evidence_references": [
            {"evidence_id": "tool:search_logs:obs-0", "relationship": "supports", "rationale": "x"}
        ], "uncertainty": None},
        affected_component={"value": "a shared backend service", "evidence_references": [
            {"evidence_id": "retrieval:chunk-1", "relationship": "supports", "rationale": "x"}
        ], "uncertainty": None},
        causal_consequence={"value": "elevated latency", "evidence_references": [
            {"evidence_id": "retrieval:chunk-1", "relationship": "supports", "rationale": "x"}
        ], "uncertainty": None},
    )
    record = _record(structured_causal_hypothesis=generic, evidence_ids=["retrieval:chunk-1", "tool:search_logs:obs-0"])
    result = map_to_v1_label(record)
    assert result.predicted_root_cause_label == "unresolved"
    assert result.provenance in ("unresolved", "ambiguous")


def test_adapter_rules_version_is_frozen():
    assert ADAPTER_RULES_VERSION == "ARGUS_CAUSAL_ADAPTER_V1"


def test_adapter_rules_hash_is_deterministic():
    assert adapter_rules_sha256() == adapter_rules_sha256()
    assert len(adapter_rules_sha256()) == 64


def test_result_forbids_unknown_fields():
    from pydantic import ValidationError

    from evaluations.causal_adapter import CausalAdapterResult

    with pytest.raises(ValidationError):
        CausalAdapterResult(
            predicted_root_cause_label="unresolved", candidate_labels=[], provenance="unresolved",
            matched_semantic_fields=[], missing_semantic_fields=[], grounding_valid=False, unexpected_field="oops",
        )
