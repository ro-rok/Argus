"""M7.4A: production-owned structured causal hypothesis contract.

Generic causal semantics only -- this schema describes an incident causally
(what component, what failure mechanism, what triggered it, what it depends
on, what it causes, what else it could be), never a benchmark label. No field
here names or encodes any evaluation-only concept (a V1 exact root-cause
label, a required concept group, a normalization alias, a canonical-cause
identifier) -- `backend/tests/test_causal_schemas.py` enforces this by
asserting none of those strings appear anywhere in this module's source.

Production must never import `backend.evaluations.*`; this module (and
`causal_grounding.py`, its sibling) is read one-directionally by
`evaluations.causal_adapter`, exactly like `evaluations.corpus` already reads
`retrieval.chunk_by_section`/`stable_chunk_id`.

Schema version
--------------
`STRUCTURED_CAUSAL_SCHEMA_VERSION = "ARGUS_STRUCTURED_CAUSAL_V2"` (M7.4 final
correctness closure) -- the Pydantic field *shape* below is unchanged from
the original M7.4A schema; the version bump tracks the paired grounding
*interpretation* change in `causal_grounding.py`
(`ARGUS_CAUSAL_GROUNDING_V1` -> `ARGUS_CAUSAL_GROUNDING_V2`: a populated
primary assertion now requires an explicit `supports` reference, not merely
any non-contradicting one), since the two are evaluated together in
practice. This affects future runs only; no already-persisted structured
hypothesis is reinterpreted under the new version.

Non-empty values (M7.4 final contract consistency closure, Item 4A)
---------------------------------------------------------------------
`NonEmptyText` enforces a trimmed, non-empty string at the Pydantic
boundary for every causal value, evidence ID, rationale, and unresolved
question -- an empty or whitespace-only value can no longer even construct
a `CausalAssertion`/`EvidenceReference`. This means a populated-but-empty
optional field (e.g. `{"triggering_change_or_condition": {"value": ""}}`)
fails validation rather than being silently coerced to `None`; the correct
representation for "not applicable" is omitting the field / passing `None`
directly, so a malformed structured-output attempt is rejected and can be
corrected by the bounded structured-output retry in
`nodes.invoke_structured_causal_hypothesis`, never silently repaired here.

Contract-version metadata (M7.4 final contract consistency closure, Item 4B)
--------------------------------------------------------------------------
`StructuredCausalContractMetadata` is a small, explicit, self-describing
record of which schema/grounding/evidence-ID contract versions a persisted
structured hypothesis was produced and validated under. It is attached
alongside the hypothesis at the incident-state result boundary
(`nodes.hypothesis_generator_node`), not inferred from which constants
happen to be imported in whatever code later reads the record -- so a
reader (including `evaluations.causal_adapter_v2`) can tell a genuine future
V2 record from a historical one that predates this field entirely, and must
never silently treat the latter as V2.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

STRUCTURED_CAUSAL_SCHEMA_VERSION = "ARGUS_STRUCTURED_CAUSAL_V2"

NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class EvidenceReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: NonEmptyText
    relationship: Literal["supports", "contradicts", "context"]
    rationale: NonEmptyText


class CausalAssertion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: NonEmptyText
    evidence_references: list[EvidenceReference] = Field(default_factory=list)
    uncertainty: str | None = None


class StructuredCausalHypothesis(BaseModel):
    """Additive to, never a replacement for, the existing free-text
    `hypothesis`/`citations` fields on `IncidentState` -- see
    `nodes.hypothesis_generator_node`."""

    model_config = ConfigDict(extra="forbid")

    affected_component: CausalAssertion
    failure_mechanism: CausalAssertion
    triggering_change_or_condition: CausalAssertion | None = None
    dependency_or_resource: CausalAssertion | None = None
    causal_consequence: CausalAssertion
    alternative_hypotheses: list[CausalAssertion] = Field(default_factory=list)
    unresolved_questions: list[NonEmptyText] = Field(default_factory=list)


class StructuredCausalContractMetadata(BaseModel):
    """Self-describing contract-version triple, attached next to every
    freshly-produced `StructuredCausalHypothesis` so it survives LangGraph
    state serialization, Redis checkpointing, Mongo persistence, API
    serialization, and evaluation-record construction without relying on a
    reader's own imported constants. Never retroactively attached to a
    historical record that predates it."""

    model_config = ConfigDict(extra="forbid")

    structured_causal_schema_version: str
    grounding_contract_version: str
    evidence_id_schema_version: str


# ---------------------------------------------------------------------------
# M8.8 Causal Contract V3 -- additive only. `StructuredCausalHypothesis` (V2)
# above, `STRUCTURED_CAUSAL_SCHEMA_VERSION`, and every V1/V2 grounding/
# evidence-ID behavior are completely unmodified by this section: V3 is a new,
# parallel structured-causal generation this codebase now produces IN
# ADDITION TO (never instead of, and never retroactively reinterpreting) the
# V2 output every incident already produced. See `nodes.hypothesis_
# generator_node`, which calls both.
#
# Motivation (M8.7 REAL-INC-001 forensic finding, `backend/evaluations/chaos/
# forensics/REAL-INC-001/report.md`, Q3): `affected_component` has no
# `Field(description=...)` and no prompt-level definition of whether it means
# the alerting/symptom service or the actual failed/root-cause component.
# Concrete proof this is a real ambiguity, not just an LLM mistake: from the
# SAME `hypothesis_generator_node` invocation and materially the same
# evidence/context, REAL-INC-001's free-text hypothesis and its
# `propose_action_node` reasoning both correctly named payment-service as the
# degraded component, while only the separate structured-output call's
# `affected_component` field said checkout-service.
#
# V3 replaces the single ambiguous field with two explicitly-defined ones:
# `symptom_component` (which service raised the alert / shows the visible
# symptoms) and `root_cause_component` (which service/component/resource is
# believed to have actually failed or degraded). They may be the same value
# for a self-contained failure, or differ for a dependency failure -- see
# each field's own description and `nodes.build_causal_hypothesis_prompt_v3`
# for a worked example of each.
# ---------------------------------------------------------------------------

STRUCTURED_CAUSAL_SCHEMA_VERSION_V3 = "ARGUS_STRUCTURED_CAUSAL_V3"

# The legacy V2 field name, kept only as a documented alias in the
# backward-compatible dict shape `structured_causal_hypothesis_v3_to_dict()`
# produces -- never a real field on this Pydantic model, and never
# independently asked of the LLM (see that function's docstring for why).
LEGACY_AFFECTED_COMPONENT_ALIAS_FIELD = "affected_component"


class StructuredCausalHypothesisV3(BaseModel):
    """M8.8 Causal Contract V3: the LLM-facing schema. Deliberately has NO
    `affected_component` field at all -- the ambiguous field this replaces
    must not be offered to the model as something it could fill in instead
    of (or inconsistently with) the two explicit fields below. A
    backward-compatible `affected_component` alias is added programmatically
    by `structured_causal_hypothesis_v3_to_dict()`, never by the model."""

    model_config = ConfigDict(extra="forbid")

    symptom_component: CausalAssertion = Field(
        description=(
            "The service/component that raised the alert or shows the user-visible "
            "symptoms -- e.g. checkout-service for a checkout-error alert, even when "
            "checkout-service's own code and infrastructure are completely healthy and "
            "the true cause lies elsewhere. This field answers 'where was the problem "
            "OBSERVED', never 'what actually failed'."
        )
    )
    root_cause_component: CausalAssertion = Field(
        description=(
            "The service/component/resource believed to be the actual failed or "
            "degraded cause of the incident -- e.g. payment-service for a "
            "payment-service outage that surfaces as checkout-service errors. In a "
            "dependency failure, this differs from symptom_component; in a "
            "self-contained failure (the alerting service's own code/resource is "
            "itself the cause), they may be the same value. Do NOT place the "
            "alerting/symptom service here unless it is itself the actual failed "
            "component -- name the real downstream cause when there is one."
        )
    )
    triggering_change_or_condition: CausalAssertion | None = None
    dependency_or_resource: CausalAssertion | None = Field(
        default=None,
        description=(
            "The downstream dependency or resource relationship involved, when "
            "applicable -- e.g. 'checkout-service's synchronous HTTP dependency on "
            "payment-service's /charge endpoint', distinct from naming "
            "root_cause_component itself."
        ),
    )
    failure_mechanism: CausalAssertion = Field(
        description="How root_cause_component actually failed (the mechanism), not how the failure was observed at symptom_component."
    )
    causal_consequence: CausalAssertion = Field(
        description="What happened as a result of the failure, as observed (typically at symptom_component)."
    )
    alternative_hypotheses: list[CausalAssertion] = Field(default_factory=list)
    unresolved_questions: list[NonEmptyText] = Field(default_factory=list)


def structured_causal_hypothesis_v3_to_dict(hypothesis: StructuredCausalHypothesisV3) -> dict:
    """The only sanctioned way to add the legacy-compatible
    `affected_component` key to a V3 hypothesis's persisted dict form: a
    plain copy of `root_cause_component`'s already-validated, already-
    evidence-grounded content -- never independently generated by the model,
    never a separate LLM call, never re-grounded on its own (grounding the
    real field, `root_cause_component`, already covers this alias's content
    identically). This exists so any V2-era reader that blindly looks up
    `affected_component` on a structured-hypothesis dict keeps getting a
    sensible, semantically-correct answer instead of a missing key -- see
    the module docstring's M8.7 motivation section."""
    dumped = hypothesis.model_dump(mode="json")
    dumped[LEGACY_AFFECTED_COMPONENT_ALIAS_FIELD] = dumped["root_cause_component"]
    return dumped
