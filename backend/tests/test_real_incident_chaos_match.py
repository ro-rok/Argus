"""M8.5 offline tests for the narrow chaos-001-specific ground-truth match
check -- keyword-level, operational-language comparison against chaos-001's
frozen ground truth. Not the general M8.6 evaluator (deferred)."""

from chaos.real_incident.chaos_match import evaluate_chaos_001_match


def _assertion(value: str) -> dict:
    return {"value": value, "evidence_references": []}


GOOD_OPERATIONAL_HYPOTHESIS = {
    "affected_component": _assertion("payment-service availability"),
    "failure_mechanism": _assertion("checkout-service payment dependency calls failed because payment-service was unavailable"),
    "dependency_or_resource": _assertion("payment-service"),
    "causal_consequence": _assertion("checkout-service checkout requests failed or returned 5xx because payment dependency calls failed"),
}


def test_good_operational_hypothesis_matches_on_every_dimension():
    result = evaluate_chaos_001_match(GOOD_OPERATIONAL_HYPOTHESIS, grounding_valid=True)
    assert result.affected_component_match is True
    assert result.failure_mechanism_match is True
    assert result.dependency_match is True
    assert result.causal_consequence_match is True
    assert result.overall_real_incident_pass is True


def test_overall_pass_requires_grounding_valid_even_with_perfect_keywords():
    result = evaluate_chaos_001_match(GOOD_OPERATIONAL_HYPOTHESIS, grounding_valid=False)
    assert result.grounding_valid is False
    assert result.overall_real_incident_pass is False


def test_none_hypothesis_fails_every_dimension():
    result = evaluate_chaos_001_match(None, grounding_valid=True)
    assert result.affected_component_match is False
    assert result.failure_mechanism_match is False
    assert result.dependency_match is False
    assert result.causal_consequence_match is False
    assert result.overall_real_incident_pass is False


def test_unrelated_hypothesis_does_not_match():
    unrelated = {
        "affected_component": _assertion("checkout-service's own promo-code cache"),
        "failure_mechanism": _assertion("a bad deploy introduced a null pointer regression"),
        "dependency_or_resource": _assertion("checkout-service's internal cache layer"),
        "causal_consequence": _assertion("checkout-service returned 5xx on promo-code requests"),
    }
    result = evaluate_chaos_001_match(unrelated, grounding_valid=True)
    assert result.affected_component_match is False
    assert result.dependency_match is False
    assert result.overall_real_incident_pass is False


def test_missing_optional_dependency_field_fails_that_dimension_only():
    partial = {
        "affected_component": _assertion("payment-service"),
        "failure_mechanism": _assertion("payment-service was unavailable so payment dependency calls failed"),
        "causal_consequence": _assertion("checkout-service returned 5xx errors"),
    }
    result = evaluate_chaos_001_match(partial, grounding_valid=True)
    assert result.affected_component_match is True
    assert result.dependency_match is False
    assert result.overall_real_incident_pass is False
