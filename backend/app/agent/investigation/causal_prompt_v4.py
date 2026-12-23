"""Causal prompt and schema, version 4.

Version 3 leaked a test answer twice: its worked example named the two services
of the dependency-failure scenario, and its schema field descriptions (sent to
the model with every structured-output call) quoted that scenario's ground
truth almost word for word. V3 is kept unchanged so that recorded results can
still be traced to what produced them. V4 uses placeholder service names only;
`tests/test_prompt_leakage.py` fails if a testbed service or ground-truth phrase
reaches any model-visible text again.

The field set and grounding rules are identical to V3.
"""

from __future__ import annotations

from pydantic import Field

from app.agent.investigation.causal_schemas import CausalAssertion, StructuredCausalHypothesisV3

CAUSAL_PROMPT_VERSION = "ARGUS_CAUSAL_PROMPT_V4"


class StructuredCausalHypothesisV4(StructuredCausalHypothesisV3):
    """A causal diagnosis of one incident, with evidence cited for every field."""

    symptom_component: CausalAssertion = Field(
        description="The service that raised the alert or shows the user-visible symptoms. It may be healthy itself."
    )
    root_cause_component: CausalAssertion = Field(
        description=(
            "The service or resource that actually failed or degraded. Name the alerting service only if the "
            "evidence shows that it is itself the failed component."
        )
    )
    dependency_or_resource: CausalAssertion | None = Field(
        default=None, description="The dependency relationship or resource involved, when the evidence shows one."
    )
    failure_mechanism: CausalAssertion = Field(description="How the root-cause component failed.")
    causal_consequence: CausalAssertion = Field(description="What was observed to happen as a result.")


def build_causal_hypothesis_prompt_v4(prompt: str, available_evidence_ids: set[str]) -> str:
    return f"""{prompt}
Available evidence IDs you may cite in evidence_references (use exactly these strings -- never invent new ones):
{sorted(available_evidence_ids)}

Populate a structured causal hypothesis using two distinct component fields:

- symptom_component: the service that raised the alert or shows the user-visible symptoms.
- root_cause_component: the service or resource that actually failed or degraded.

They are the same service only when the evidence shows the alerting service failed on its own.
For example, if service-A raises an alert and the evidence shows that service-B, which service-A
calls, is the one failing, then symptom_component is service-A and root_cause_component is
service-B. If service-C alerts on its own resource exhaustion, both fields are service-C.

symptom_component, root_cause_component, failure_mechanism, and causal_consequence are
required; triggering_change_or_condition and dependency_or_resource are optional --
omit a field entirely (do not include it with an empty value) when no supporting
evidence exists for it.

For every populated primary causal field, include at least one evidence reference from the
list above whose relationship is "supports". Cite tool observations that returned data for
what happened in this incident. A runbook section, a failed call, or a search that matched
nothing does not show that anything happened. A "context" reference may supplement support
but cannot ground a field by itself, and a "contradicts" reference never counts as support.

Each alternative hypothesis must cite at least one known evidence reference.

Use only the exact evidence IDs listed above. Never invent an evidence ID.
"""
