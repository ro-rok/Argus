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
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EvidenceReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    relationship: Literal["supports", "contradicts", "context"]
    rationale: str


class CausalAssertion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str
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
    unresolved_questions: list[str] = Field(default_factory=list)
