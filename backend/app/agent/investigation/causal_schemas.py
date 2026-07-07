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
