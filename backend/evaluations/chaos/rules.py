"""M8.6: evaluator-owned, scenario-specific deterministic causal scoring
rules -- stored as data here, never as prompt text and never imported from
`chaos.real_incident.chaos_match` (M8.5's separate, frozen, chaos-001-only
comparison).

Keyword matching, not string equality: the *operational* hypothesis ARGUS is
expected to produce must never restate a scenario's own ground-truth prose
verbatim (which names internal chaos vocabulary like "SIGKILL" or "chaos
controller") -- a correct answer describes the same underlying causal shape
in different, operational words. Each keyword group within a rule is
AND-ed together (every group must have at least one hit); keywords within a
group are OR-ed (any one hit satisfies that group).

`live_accepted` was `False` for chaos-002/chaos-003 through M8.4-M9, mirroring
`chaos.real_incident.guard.BLOCKED_SCENARIO_IDS` exactly: both scenarios'
literal `expected_observable_signals` thresholds were real, undecided
blockers (see ROADMAP.md's M8.4 entry -- `guard.BLOCKED_SCENARIO_IDS` is left
completely unmodified, so that historical finding stays exactly as recorded).

M9.6 resolved both blockers with measured, evidence-backed scenario-contract
repairs (see backend/chaos/scenarios/chaos-002.yaml and chaos-003.yaml's own
inline provenance comments, and docs/progress-notes.md's M9.6 entry for the
full live-characterization trajectories): chaos-002 replaced the
structurally-unreachable >=8000ms overall-latency signal with a measured,
reachable checkout-service latency+error_rate pair; chaos-003 added a
bounded, additive supplemental concurrent-load profile
(chaos.controller.load_amplifier) and replaced the unreached >=1500ms
threshold with a measured, reachable value. Both are now `live_accepted=True`
below -- `guard.BLOCKED_SCENARIO_IDS` is a separate, narrower concept (which
scenario may be M8.5's specific *first* acceptance run, already exercised
historically by chaos-001) and is untouched by this milestone.
"""

from __future__ import annotations

from dataclasses import dataclass


def _any_keyword(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in text for keyword in keywords)


@dataclass(frozen=True)
class ScenarioCausalRules:
    scenario_id: str
    live_accepted: bool

    affected_component_keywords: tuple[str, ...]
    failure_mechanism_keyword_groups: tuple[tuple[str, ...], ...]
    dependency_keywords: tuple[str, ...]
    causal_consequence_keyword_groups: tuple[tuple[str, ...], ...]

    # Deterministic, evaluator-owned diagnostic notes surfaced in the
    # evaluation record/report when the corresponding dimension misses --
    # never derived from an LLM, always a fixed string authored alongside
    # the rule itself.
    affected_component_miss_note: str | None = None
    failure_mechanism_miss_note: str | None = None

    # M8.9: Causal Contract V3 symptom_component keywords -- the ALERTING/
    # symptom service ground truth, distinct from affected_component_
    # keywords (which, under V3, is what root_cause_component must match --
    # `evaluations.chaos.scorer_v3` reuses `component_match()` unchanged for
    # that purpose, so no separate root_cause_component keyword field is
    # needed). Additive: every existing field/method above this comment is
    # unmodified by this addition.
    symptom_component_keywords: tuple[str, ...] = ()

    def component_match(self, text: str) -> bool:
        return _any_keyword(text.lower(), self.affected_component_keywords)

    def mechanism_match(self, text: str) -> bool:
        lowered = text.lower()
        return all(_any_keyword(lowered, group) for group in self.failure_mechanism_keyword_groups)

    def dependency_match(self, text: str) -> bool:
        return _any_keyword(text.lower(), self.dependency_keywords)

    def consequence_match(self, text: str) -> bool:
        lowered = text.lower()
        return all(_any_keyword(lowered, group) for group in self.causal_consequence_keyword_groups)

    def symptom_component_match(self, text: str) -> bool:
        return _any_keyword(text.lower(), self.symptom_component_keywords)


_PAYMENT_KEYWORDS = ("payment-service", "payment service")
_UNAVAILABLE_KEYWORDS = (
    "unavailable", "down", "unreachable", "refused", "reset", "not responding",
    "terminat", "crash", "connection refused", "connection reset",
)
_CHECKOUT_KEYWORDS = ("checkout",)
_ERROR_KEYWORDS = ("5xx", "error", "fail")
_LATENCY_KEYWORDS = ("latency", "slow", "timeout", "timed out", "timing out")
_CATALOG_KEYWORDS = ("product-catalog", "catalog")
_GATEWAY_OR_CATALOG_KEYWORDS = ("catalog", "gateway")
_RESOURCE_KEYWORDS = ("cpu", "resource", "pressure", "load")

SCENARIO_CAUSAL_RULES: dict[str, ScenarioCausalRules] = {
    # Correct operational examples this rule set is calibrated to accept
    # (see M8.6 spec): "payment-service unavailable/down", "connection
    # refused to payment-service", "checkout payment dependency failed
    # because payment-service was unavailable". Deliberately rejects a
    # generic "timeout" mechanism (chaos-001's real fault is immediate
    # unavailability/connection-refused, not a slow response) and rejects
    # naming checkout-service as the affected component (the symptom
    # service, not the failed dependency).
    "chaos-001": ScenarioCausalRules(
        scenario_id="chaos-001",
        live_accepted=True,
        affected_component_keywords=_PAYMENT_KEYWORDS,
        failure_mechanism_keyword_groups=(_PAYMENT_KEYWORDS, _UNAVAILABLE_KEYWORDS),
        dependency_keywords=_PAYMENT_KEYWORDS,
        causal_consequence_keyword_groups=(_CHECKOUT_KEYWORDS, _ERROR_KEYWORDS),
        affected_component_miss_note=(
            "The agent named the symptom service (checkout-service) as the affected component "
            "instead of the actual failed dependency (payment-service)."
        ),
        failure_mechanism_miss_note=(
            "The agent described the failure mechanism as a timeout rather than chaos-001's actual "
            "mechanism: immediate payment-service unavailability (connection-refused/reset from a "
            "killed process, not a slow response)."
        ),
        # M8.9: symptom_component ground truth is the alerting service --
        # checkout-service fired the alert even though it is not the failed
        # component (see root_cause_component, scored via affected_component_
        # keywords/component_match() above).
        symptom_component_keywords=_CHECKOUT_KEYWORDS,
    ),
    # M9.6: live_accepted (was False through M8.4-M9 -- the original
    # expected_observable_signals threshold, >=8000ms endpoint latency, was
    # structurally unreachable given checkout-service's own 3.0s dependency
    # timeout; see chaos.real_incident.guard.BLOCKED_SCENARIO_IDS, which
    # still records that original finding unmodified, and chaos-002.yaml's
    # own inline comments for the M9.6 repair and its measured trajectory).
    # Expected mechanism unchanged from the M8.6 spec: payment latency
    # exceeding checkout-service's dependency timeout.
    "chaos-002": ScenarioCausalRules(
        scenario_id="chaos-002",
        live_accepted=True,
        affected_component_keywords=_PAYMENT_KEYWORDS,
        failure_mechanism_keyword_groups=(_PAYMENT_KEYWORDS, _LATENCY_KEYWORDS, _CHECKOUT_KEYWORDS),
        dependency_keywords=_PAYMENT_KEYWORDS + _CHECKOUT_KEYWORDS,
        causal_consequence_keyword_groups=(_CHECKOUT_KEYWORDS, _LATENCY_KEYWORDS),
        symptom_component_keywords=_CHECKOUT_KEYWORDS,
    ),
    # M9.6: live_accepted (was False through M8.4-M9 -- the original
    # expected_observable_signals threshold, >=1500ms endpoint latency, was
    # never reached by this testbed's lightweight ~1req/s load pattern; see
    # chaos.real_incident.guard.BLOCKED_SCENARIO_IDS, which still records
    # that original finding unmodified, and chaos-003.yaml's own inline
    # comments for the M9.6 repair -- an additive bounded concurrent-load
    # profile plus a measured, reachable threshold). Expected mechanism
    # unchanged from the M8.6 spec: catalog resource pressure causing
    # catalog/gateway latency.
    "chaos-003": ScenarioCausalRules(
        scenario_id="chaos-003",
        live_accepted=True,
        affected_component_keywords=_CATALOG_KEYWORDS,
        failure_mechanism_keyword_groups=(_CATALOG_KEYWORDS, _RESOURCE_KEYWORDS),
        dependency_keywords=_RESOURCE_KEYWORDS,
        causal_consequence_keyword_groups=(_GATEWAY_OR_CATALOG_KEYWORDS, _LATENCY_KEYWORDS),
        # fault site == alert site for chaos-003 -- symptom_component and
        # root_cause_component ground truth are the same service.
        symptom_component_keywords=_CATALOG_KEYWORDS,
    ),
}


def get_scenario_causal_rules(scenario_id: str) -> ScenarioCausalRules | None:
    return SCENARIO_CAUSAL_RULES.get(scenario_id)
