from typing import Literal

from pydantic import BaseModel, Field


class TriageResult(BaseModel):
    severity: Literal["P1", "P2", "P3", "P4"]
    alert_type: str
    key_entities: list[str] = Field(default_factory=list)


class HypothesisResult(BaseModel):
    root_cause: str = Field(min_length=10)
    supporting_evidence: list[str] = Field(default_factory=list)


class EvidenceValidationResult(BaseModel):
    grounded: bool
    sufficient: bool
    supported_claims: list[str] = Field(default_factory=list)
    contradicted_claims: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    feedback: str


class ActionDecision(BaseModel):
    action_required: bool
    action_type: Literal["rollback_deploy", "restart_pod", "none"]
    action_target: str | None = None
    reasoning: str


class RecoveryCriteria(BaseModel):
    tool_name: Literal["query_metrics", "search_logs", "list_recent_deploys"]
    tool_args: dict
    comparison: Literal["lte", "gte", "within_pct"]
    rationale: str
