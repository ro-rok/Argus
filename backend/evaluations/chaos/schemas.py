"""M8.6: typed contracts for the general, reusable chaos real-incident
evaluator.

Deliberately separate from `backend/evaluations/schemas.py` (the frozen M7
E2E benchmark contract, `ARGUS_E2E_BASELINE_V1` / `ARGUS_E2E_CAUSAL_
COMPARISON_V1`) and from `backend/chaos/real_incident/chaos_match.py` (M8.5's
narrow, chaos-001-only, pre-registered comparison -- kept as-is and never
modified here).

`bool | None` is used throughout the scoring fields: `None` means "not
assessed" (e.g. a scenario blocked from live acceptance, or no real incident
run was ever attempted), which is intentionally distinct from `False`
("assessed and failed") -- see `evaluations.chaos.scorer`'s module docstring
for why this distinction matters (a chaos-002/003 threshold blocker must
never be silently reported as a failed agent diagnosis).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ARGUS_CHAOS_EVALUATION_V1 = "ARGUS_CHAOS_EVALUATION_V1"

LiveValidationStatus = Literal["live_accepted", "blocked_not_live_validated"]

# Evaluator-owned deterministic taxonomy. Symmetric match/miss (or
# passed/failed) pairs are provided for every scored dimension so a reader
# can tell "assessed and correct" from "assessed and wrong" from "not
# assessed" (absence of both tags) at a glance -- the M8.6 spec's own list of
# categories is illustrative ("such as"), not exhaustive; this is a superset
# that always contains the literal strings it names.
FailureTaxonomyTag = Literal[
    "affected_component_match",
    "affected_component_miss",
    "failure_mechanism_match",
    "failure_mechanism_miss",
    "dependency_match",
    "dependency_miss",
    "consequence_match",
    "consequence_miss",
    "grounding_passed",
    "grounding_failed",
    "real_provider_evidence_passed",
    "real_provider_evidence_failed",
    "chaos_recovery_poll_timeout",
    "chaos_execution_failed",
    "threshold_contract_blocker",
    "scenario_not_live_validated",
    "alert_contamination_failure",
    "evidence_id_failure",
    "mock_evidence_leak",
]


class StrictChaosEvalModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChaosDimensionScores(StrictChaosEvalModel):
    affected_component_correct: bool | None = None
    failure_mechanism_correct: bool | None = None
    dependency_or_resource_correct: bool | None = None
    causal_consequence_correct: bool | None = None
    grounding_valid: bool | None = None
    evidence_ids_valid: bool | None = None
    real_provider_evidence_present: bool | None = None
    alert_contamination_absent: bool | None = None
    chaos_restored: bool | None = None
    testbed_recovered: bool | None = None


class ProviderEvidenceSummaryModel(StrictChaosEvalModel):
    has_prometheus_metric_evidence: bool
    has_structured_log_evidence: bool
    contains_mock_evidence: bool
    query_provenance_present_for_real_evidence: bool
    all_real_no_mock: bool


class EvidenceIdSummaryModel(StrictChaosEvalModel):
    total_evidence_ids: int
    valid_count: int
    invalid_count: int
    all_valid: bool


class GroundingSummaryModel(StrictChaosEvalModel):
    structured_causal_status: str
    grounding_contract_version: str | None = None
    ran_under_current_grounding_contract: bool
    grounding_valid: bool


class ChaosEvaluationRecord(StrictChaosEvalModel):
    contract_version: Literal[ARGUS_CHAOS_EVALUATION_V1] = ARGUS_CHAOS_EVALUATION_V1
    evaluation_run_id: str
    incident_id: str | None = None
    scenario_id: str
    real_incident_run_id: str | None = None
    chaos_execution_id: str | None = None
    scenario_contract_version: str | None = None
    real_incident_contract_version: str | None = None

    live_validation_status: LiveValidationStatus

    provider_evidence_summary: ProviderEvidenceSummaryModel | None = None
    evidence_id_summary: EvidenceIdSummaryModel | None = None
    grounding_summary: GroundingSummaryModel | None = None

    dimension_scores: ChaosDimensionScores

    infrastructure_valid: bool | None = None
    evidence_pipeline_valid: bool | None = None
    causal_diagnosis_valid: bool | None = None
    overall_real_incident_pass: bool

    failure_taxonomy: list[FailureTaxonomyTag] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    source_artifact_paths: dict[str, str] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# M8.9: additive V3-aware causal-contract comparison. Nothing above this
# comment (ChaosDimensionScores, ChaosEvaluationRecord, ChaosEvaluationRun
# Summary) is modified -- the frozen M8.6 V2 evaluator contract is untouched.
#
# `ARGUS_STRUCTURED_CAUSAL_V2`/`_V3` are duplicated from `app.agent.
# investigation.causal_schemas`, not imported -- `evaluations.chaos` has zero
# import dependency on `backend/app/` (see this package's `__init__.py` and
# its own isolation test), mirroring how `chaos/schemas.py` duplicates
# `app/domain/metrics.py`'s small vocabulary rather than importing it.
# ---------------------------------------------------------------------------

CAUSAL_CONTRACT_V2 = "ARGUS_STRUCTURED_CAUSAL_V2"
CAUSAL_CONTRACT_V3 = "ARGUS_STRUCTURED_CAUSAL_V3"

CausalContractVersion = Literal["ARGUS_STRUCTURED_CAUSAL_V2", "ARGUS_STRUCTURED_CAUSAL_V3"]
ComponentScoringField = Literal["affected_component", "root_cause_component"]

# V3-specific taxonomy tags -- symmetric to FailureTaxonomyTag's pattern,
# additive (FailureTaxonomyTag itself is unmodified).
CausalContractV3TaxonomyTag = Literal[
    "symptom_component_match",
    "symptom_component_miss",
    "root_cause_component_match",
    "root_cause_component_miss",
    "failure_mechanism_match",
    "failure_mechanism_miss",
    "dependency_match",
    "dependency_miss",
    "consequence_match",
    "consequence_miss",
    "grounding_passed",
    "grounding_failed",
    "scenario_not_live_validated",
]


class ChaosDimensionScoresV3(StrictChaosEvalModel):
    """The Causal Contract V3 causal-diagnosis dimensions only --
    infrastructure/evidence-pipeline/provider/contamination dimensions are
    shared with V2 (same underlying run) and live on `ChaosCausalContract
    ComparisonRecord` directly rather than being duplicated here."""

    symptom_component_correct: bool | None = None
    root_cause_component_correct: bool | None = None
    failure_mechanism_correct: bool | None = None
    dependency_or_resource_correct: bool | None = None
    causal_consequence_correct: bool | None = None


class ChaosCausalContractComparisonRecord(StrictChaosEvalModel):
    """M8.9: scores the SAME real-incident run under both the frozen V2
    evaluator (`evaluations.chaos.scorer.build_evaluation_record`, called
    unmodified) and the additive V3 evaluator (`evaluations.chaos.
    scorer_v3`), side by side -- never collapsing them into a single
    verdict. `causal_contract_scored`/`component_scoring_field`/
    `scoring_fallback_reason` describe the Phase A selection rule (prefer
    V3 when `structured_causal_status_v3 == "ok"`, else fall back to V2)
    used for any caller that wants a single "primary" verdict; the v2_*/
    v3_* fields below always report BOTH independently regardless of which
    one was selected."""

    contract_version: Literal[ARGUS_CHAOS_EVALUATION_V1] = ARGUS_CHAOS_EVALUATION_V1
    evaluation_run_id: str
    incident_id: str | None = None
    scenario_id: str
    real_incident_run_id: str | None = None
    chaos_execution_id: str | None = None

    # Shared, hypothesis-version-agnostic dimensions (same underlying run).
    infrastructure_valid: bool | None = None
    evidence_pipeline_valid: bool | None = None
    alert_contamination_absent: bool | None = None
    provider_evidence_summary: ProviderEvidenceSummaryModel | None = None
    evidence_id_summary: EvidenceIdSummaryModel | None = None

    v2_dimension_scores: ChaosDimensionScores
    v2_grounding_valid: bool | None = None
    v2_causal_diagnosis_valid: bool | None = None
    v2_overall_pass: bool = False

    v3_available: bool = False
    v3_dimension_scores: ChaosDimensionScoresV3 = Field(default_factory=ChaosDimensionScoresV3)
    v3_grounding_valid: bool | None = None
    v3_causal_diagnosis_valid: bool | None = None
    v3_overall_pass: bool = False

    causal_contract_scored: CausalContractVersion = CAUSAL_CONTRACT_V2
    component_scoring_field: ComponentScoringField = "affected_component"
    symptom_component_observed: str | None = None
    root_cause_component_observed: str | None = None
    scoring_fallback_reason: str | None = None

    failure_taxonomy_v3: list[CausalContractV3TaxonomyTag] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    source_artifact_paths: dict[str, str] = Field(default_factory=dict)


class ChaosEvaluationRunSummary(StrictChaosEvalModel):
    contract_version: Literal[ARGUS_CHAOS_EVALUATION_V1] = ARGUS_CHAOS_EVALUATION_V1
    evaluation_run_id: str
    timestamp: str
    record_count: int
    live_accepted_count: int
    blocked_count: int
    overall_pass_count: int
    infrastructure_valid_count: int
    evidence_pipeline_valid_count: int
    causal_diagnosis_valid_count: int
    scenario_ids: list[str] = Field(default_factory=list)
