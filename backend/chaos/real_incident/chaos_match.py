"""M8.5 Phase 5: a narrow, chaos-001-specific, keyword-level comparison of
the production structured causal hypothesis against chaos-001's frozen
`ground_truth_causal_dimensions` -- explicitly NOT the general M8.6 chaos
evaluator (deferred). This module only knows how to score chaos-001; it is
not a reusable scoring engine for arbitrary scenarios.

Keyword matching, not string equality, because the *operational* hypothesis
the agent is expected to produce (see the M8.5 spec's PHASE 4 "expected
operational causal answer") must never restate chaos-001's own ground-truth
prose (which literally says "SIGKILL", "chaos controller") -- a correct
agent answer describes the same underlying causal shape in different,
operational words. `overall_real_incident_pass` additionally requires
`grounding_valid` (imported by the caller, not this module -- see
`grounding_check.py`) as a precondition: a hypothesis that merely happens to
use the right keywords without being evidence-grounded is not a real pass.
"""

from __future__ import annotations

from dataclasses import dataclass


def _text(assertion: dict | None) -> str:
    if not assertion:
        return ""
    return str(assertion.get("value", "")).lower()


def _any_keyword(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in text for keyword in keywords)


_PAYMENT_KEYWORDS = ("payment-service", "payment service")
_UNAVAILABLE_KEYWORDS = ("unavailable", "down", "unreachable", "fail", "refused", "reset", "not responding", "terminat", "crash")
_CHECKOUT_KEYWORDS = ("checkout",)
_ERROR_KEYWORDS = ("5xx", "error", "fail")


@dataclass(frozen=True)
class ChaosMatchSummary:
    affected_component_match: bool
    failure_mechanism_match: bool
    dependency_match: bool
    causal_consequence_match: bool
    grounding_valid: bool

    @property
    def overall_real_incident_pass(self) -> bool:
        return (
            self.affected_component_match
            and self.failure_mechanism_match
            and self.dependency_match
            and self.causal_consequence_match
            and self.grounding_valid
        )

    def to_dict(self) -> dict:
        return {
            "affected_component_match": self.affected_component_match,
            "failure_mechanism_match": self.failure_mechanism_match,
            "dependency_match": self.dependency_match,
            "causal_consequence_match": self.causal_consequence_match,
            "grounding_valid": self.grounding_valid,
            "overall_real_incident_pass": self.overall_real_incident_pass,
        }


def evaluate_chaos_001_match(structured_causal_hypothesis: dict | None, *, grounding_valid: bool) -> ChaosMatchSummary:
    """`structured_causal_hypothesis` is the plain dict already stored on
    incident state (`StructuredCausalHypothesis.model_dump(mode="json")`),
    or `None` if generation failed -- every match is then correctly `False`."""
    hypothesis = structured_causal_hypothesis or {}

    affected_component = _text(hypothesis.get("affected_component"))
    failure_mechanism = _text(hypothesis.get("failure_mechanism"))
    dependency_or_resource = _text(hypothesis.get("dependency_or_resource"))
    causal_consequence = _text(hypothesis.get("causal_consequence"))

    return ChaosMatchSummary(
        affected_component_match=_any_keyword(affected_component, _PAYMENT_KEYWORDS),
        failure_mechanism_match=(
            _any_keyword(failure_mechanism, _PAYMENT_KEYWORDS) and _any_keyword(failure_mechanism, _UNAVAILABLE_KEYWORDS)
        ),
        dependency_match=_any_keyword(dependency_or_resource, _PAYMENT_KEYWORDS),
        causal_consequence_match=(
            _any_keyword(causal_consequence, _CHECKOUT_KEYWORDS) and _any_keyword(causal_consequence, _ERROR_KEYWORDS)
        ),
        grounding_valid=grounding_valid,
    )
