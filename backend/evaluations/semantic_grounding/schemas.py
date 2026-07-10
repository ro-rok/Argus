"""M9.7 Phase F/G: typed schemas for the frozen semantic-grounding
evaluation set and its evaluation results. Evaluation-only -- read one-
directionally from `app.agent.investigation.{semantic_grounding,
causal_grounding,causal_schemas,evidence_identity}`, exactly like every
other `evaluations.*` package reads production modules."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FROZEN_CASE_SET_VERSION = "ARGUS_SEMANTIC_GROUNDING_EVAL_SET_V1"

CaseSource = Literal["real_artifact", "constructed_from_real_evidence", "constructed_synthetic"]
CaseCategory = Literal[
    "required_negative", "positive", "edge_zero_match_negative_claim", "edge_tool_failure",
    "edge_query_rejected", "edge_partial_support", "edge_multi_evidence_partial",
    "edge_multi_evidence_contradiction", "edge_runbook_description_only", "edge_dependency_graph_alone",
    "edge_symptom_vs_cause", "edge_numeric_mismatch",
]
SemanticSupportStatus = Literal["supported", "unsupported", "contradicted", "insufficient_evidence", "not_assessable"]


class FrozenCase(BaseModel):
    """One frozen claim-evidence pair. `evidence`/`retrieved_chunks` use the
    exact same dict shapes `state['evidence']`/`state['retrieved_chunks']`
    use in production (see `app.agent.investigation.nodes.gather_evidence_
    node`/`retrieve_context_node`) so a case can be fed directly through
    `semantic_grounding.validate_semantic_grounding_v3` with zero adaptation."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    category: CaseCategory
    source: CaseSource
    incident_id: str
    assertion_field: str
    assertion_value: str
    supports_evidence_ids: list[str]
    contradicts_evidence_ids: list[str] = Field(default_factory=list)
    evidence: list[dict] = Field(default_factory=list)
    retrieved_chunks: list[dict] = Field(default_factory=list)
    expected_semantic_support_status: SemanticSupportStatus
    real_source_reference: str | None = None
    derivation_note: str


class CaseResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str
    category: str
    assertion_field: str
    assertion_value: str
    expected_result: SemanticSupportStatus
    v2_result: Literal["grounded", "structurally_invalid"]
    v3_result: SemanticSupportStatus
    v3_matches_expected: bool
    deterministic_guard_applied: bool
    semantic_judge_called: bool
    validator_model: str | None
    reason_codes: list[str] = Field(default_factory=list)


class ConfusionCell(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected: str
    actual: str
    count: int


class EvaluationSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = FROZEN_CASE_SET_VERSION
    case_count: int
    overall_accuracy: float
    false_support_rate: float
    false_support_count: int
    false_rejection_rate: float
    false_rejection_count: int
    contradiction_detection_accuracy: float | None
    contradiction_assessable_count: int
    deterministic_guard_coverage: float
    semantic_judge_invocation_rate: float
    confusion_matrix: list[ConfusionCell]
    judge_model_id: str | None
