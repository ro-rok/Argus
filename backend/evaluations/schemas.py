"""Typed contracts for M7 evaluation records and run summaries.

Frozen for evaluator_version = ARGUS_E2E_BASELINE_V1 (see
ARGUS_E2E_EVALUATION_V1.md). These models describe the SHAPE of what M7.2/M7.3
will populate; M7.1/M7.1-correction do not run the benchmark and produce no real
instances of `EvaluationRunSummary` with computed metrics.

Sentinel strings represent fields that are genuinely unavailable, not assessable
within the current execution boundary, or not assessed because no objective
ground-truth contract exists for them -- never a falsified/guessed value.

Corrected in the M7.1 correction pass (Fix 1): root-cause correctness (PRIMARY,
exact) and category correctness (SECONDARY, coarse) are now tracked as
independent fields with independent normalization provenance -- a record can be
`category_correct=True` while `root_cause_correct=False` (a plausible-sounding but
wrong guess), and the headline metric is root-cause Hit@1, never category Hit@1.
"""

from typing import Literal

from pydantic import BaseModel, Field

NOT_AVAILABLE = "not_available"
NOT_ASSESSABLE = "not_assessable"
NOT_ASSESSED = "not_assessed"
NOT_REACHED_WITHIN_BOUNDARY = "not_reached_within_evaluation_boundary"

NormalizationProvenance = Literal["structured", "deterministic_alias", "deterministic_keyword", "unresolved"]

DecisionStatus = Literal[
    "action_proposed_pending_approval",
    "no_action_reported",
    "escalated_insufficient_evidence",
    "baseline_capture_failed",
    "not_reached",
]


class IncidentEvaluationRecord(BaseModel):
    evaluator_version: str
    evaluation_run_id: str
    incident_id: str
    service: str
    category: str | None = None

    # PRIMARY metric: exact, incident-specific root cause (State C, manifest
    # `expected_root_cause_label`, see root_cause_label_map_v1.json).
    expected_root_cause_label: str
    predicted_root_cause_label: str
    root_cause_normalization_provenance: NormalizationProvenance
    root_cause_normalization_candidates: list[str] = Field(default_factory=list)
    root_cause_correct: bool | None = None

    # SECONDARY metric: coarse service+category label (State B). Must never be
    # reported or referred to as "root-cause correctness".
    expected_category_label: str | None = None
    predicted_category_label: str | None = None
    category_normalization_provenance: NormalizationProvenance | None = None
    category_normalization_candidates: list[str] = Field(default_factory=list)
    category_correct: bool | None = None

    deterministic_confidence: float | None = None
    confidence_components: dict[str, float] | None = None

    decision_status: DecisionStatus
    escalation_status: bool = False
    # Both fields are only ever meaningfully decided by verify_recovery_node, which
    # sits outside the frozen M7 execution boundary (Phase 5) for every scored
    # incident. The sentinel is deliberately distinct from the production value
    # "unresolved" so a reader never mistakes "the evaluator stopped before this was
    # decided" for "the graph decided this was unresolved".
    resolution_status: str = NOT_REACHED_WITHIN_BOUNDARY
    trust_level: str = NOT_REACHED_WITHIN_BOUNDARY

    evidence_rounds: int = 0
    evidence_sufficient: bool | None = None
    supported_evidence_count: int = 0
    contradicted_evidence_count: int = 0
    missing_evidence_count: int = 0

    # No structured tool-planning output exists (`plan_investigation_node` returns
    # free-text prose); only which tools were actually *called* is structured.
    tools_planned: list[str] | None = None
    tools_executed: list[str] = Field(default_factory=list)
    tool_success_count: int = 0
    tool_failure_count: int = 0

    retrieved_chunk_ids: list[str] = Field(default_factory=list)
    retrieved_sections: list[str] = Field(default_factory=list)
    retrieval_hit_at_2: bool | None = None

    # Evaluator-measured wall-clock time around the bounded graph invocation, not a
    # production-recorded per-node latency (no timing instrumentation exists on
    # IncidentState/IncidentRecord today).
    investigation_latency_ms: float | None = None

    # No incident-correlated provider/model or token-usage data exists today.
    # `GroqFailoverClient.LLM_FAILOVER_EVENTS` records model/key/outcome but is a
    # process-global list with no incident_id correlation field.
    provider_metadata: str = NOT_AVAILABLE
    token_usage: str = NOT_AVAILABLE

    # No stable claim -> evidence-entry identifiers exist (supported_claims /
    # contradicted_claims are free-text strings), so per-claim provenance cannot be
    # checked mechanically.
    evidence_reference_validity: str = NOT_ASSESSABLE
    # MetricObservation-based numeric provenance exists in app.domain.metrics, but
    # only on the recovery-verification path, which sits outside the M7 boundary.
    numeric_provenance: str = NOT_ASSESSABLE
    # No objective expected-tool or expected-action contract exists in the golden
    # dataset (data/synthetic/incidents.json has no such field) -- inventing one now
    # would be exactly the "manufactured ground truth" this pass must not do.
    wrong_tool_selection: str = NOT_ASSESSED
    correct_hypothesis_bad_action: str = NOT_ASSESSED

    failure_categories: list[str] = Field(default_factory=list)
    raw_hypothesis_text: str | None = None
    evaluation_errors: list[str] = Field(default_factory=list)


class EvaluationRunSummary(BaseModel):
    evaluator_version: str
    evaluation_run_id: str
    timestamp: str
    dataset_version: str
    corpus_identifier: str

    incident_count: int
    scored_incident_count: int = 0
    evaluation_error_count: int = 0

    # PRIMARY headline metric -- exact root-cause correctness. Never conflate with
    # category_hit_at_1 below, which is a secondary, coarser signal only.
    root_cause_hit_at_1: float | None = None
    category_hit_at_1: float | None = None
    retrieval_hit_at_2: float | None = None
    evidence_sufficiency_rate: float | None = None
    escalation_rate: float | None = None
    confidently_wrong_rate: float | None = None
    high_confidence_error_rate: float | None = None
    tool_success_rate: float | None = None

    average_evidence_rounds: float | None = None
    median_evidence_rounds: float | None = None
    maximum_evidence_rounds: int | None = None

    p50_latency_ms: float | None = None
    p95_latency_ms: float | None = None

    brier_score: float | None = None
    expected_calibration_error: float | None = None
    confidence_band_results: dict | None = None
    selective_accuracy_results: dict | None = None

    # Frozen evaluation-only analysis constant (see Fix 4 / evaluations/thresholds.py).
    # No single production confidence threshold exists to adopt instead.
    high_confidence_threshold: float | None = None
    high_confidence_threshold_source: str | None = None

    failure_category_counts: dict[str, int] = Field(default_factory=dict)
    service_breakdown: dict[str, dict] = Field(default_factory=dict)
    category_breakdown: dict[str, dict] | None = None

    evidence_reference_validity: str = NOT_ASSESSABLE
    numeric_provenance_completeness: str = NOT_ASSESSABLE

    is_baseline: bool = False
    baseline_locked: bool = False

    # Additive M7.2 field (offline evaluation engine): the full numerator/
    # denominator/bin-level detail behind the summary rates above (e.g. Hit@1
    # unresolved-prediction count, ECE bin table, overconfident-failures list,
    # per-incident failure-taxonomy tags). Optional and additive -- every M7.1
    # record/summary that predates this field remains valid with it left `None`.
    metrics_detail: dict | None = None
