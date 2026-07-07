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

M7.2 final correction pass, Fix 2 + Fix 3
------------------------------------------
`IncidentEvaluationRecord` and `EvaluationRunSummary` now inherit
`StrictEvaluationModel` (`evaluations.metric_schemas`, `extra="forbid"`) -- an
unknown field (a typo, or a hand-edited/corrupted JSON artifact) fails
validation instead of being silently dropped. `EvaluationRunSummary` also gained
a `model_validator(mode="after")` (Fix 3) enforcing that every summary field
duplicating a `metrics_detail` value (`root_cause_hit_at_1`, `category_hit_at_1`,
`retrieval_hit_at_2`, `evidence_sufficiency_rate`, `escalation_rate`,
`tool_success_rate`, `average/median/maximum_evidence_rounds`,
`p50/p95_latency_ms`, `brier_score`, `expected_calibration_error`,
`confidently_wrong_rate`, `high_confidence_error_rate`,
`failure_category_counts`, `service_breakdown`, `category_breakdown`) is
exactly equal (small float tolerance) to its `metrics_detail` source, and that
`scored_incident_count + evaluation_error_count == incident_count` and
`metrics_detail.root_cause_hit_at_1.denominator == scored_incident_count`. A
malformed summary with disagreeing top-level/detail values can no longer
validate -- the report renderer trusts this, it does not re-derive or
cross-check it itself.
"""

import math
from typing import Literal

from pydantic import Field, model_validator

from evaluations.metric_schemas import BreakdownMetric, EvaluationMetricsDetail, StrictEvaluationModel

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

# M7.2 correction pass, Fix 3: the reserved evaluator-version identifier for the
# eventual first genuine live run (see ARGUS_E2E_EVALUATION_V1.md Section 9).
# No offline/fixture run and no live-non-baseline run may ever claim it; a
# live-baseline run must use exactly this value. See `EvaluationRunMode` and
# `evaluations.engine.evaluate_records()`.
RESERVED_BASELINE_EVALUATOR_VERSION = "ARGUS_E2E_BASELINE_V1"

# Explicit run-mode identity -- replaces inferring baseline status from an
# arbitrary evaluator_version string. Offline-fixture and live-nonbaseline runs
# are never baselines; only live_baseline runs are, and even then
# `baseline_locked` becomes true only once the immutable artifact commit
# actually succeeds (see `evaluations.artifacts.finalize_and_write_evaluation_run`).
EvaluationRunMode = Literal["offline_fixture", "live_baseline", "live_nonbaseline"]


class RunModeViolationError(ValueError):
    """Raised when `evaluator_version` does not match the invariant required
    by a requested `EvaluationRunMode` -- see `evaluations.engine.evaluate_records()`
    and `evaluations.artifacts.finalize_and_write_evaluation_run()`, which both
    independently enforce this (defense in depth)."""


class IncidentEvaluationRecord(StrictEvaluationModel):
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

    # M7.4C: additive, optional fields carrying the production-owned
    # structured causal hypothesis (see
    # app.agent.investigation.causal_schemas.StructuredCausalHypothesis) and
    # its stable evidence-ID inventory, so `evaluations.causal_adapter` can
    # map it to the frozen V1 label space and independently re-verify
    # grounding. Both default to a value that parses on every already-frozen
    # record (including ARGUS_E2E_BASELINE_V1's own records.json, which
    # predates this field and simply has no such key) -- never retroactively
    # rewritten, never required.
    structured_causal_hypothesis: dict | None = None
    structured_causal_status: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)

    # M7.4 final contract consistency closure, Item 4B: the self-describing
    # contract-version triple attached alongside a freshly-produced
    # structured hypothesis (see
    # app.agent.investigation.causal_schemas.StructuredCausalContractMetadata).
    # Additive and optional, exactly like the two fields above -- absent on
    # every already-frozen record (including this evaluator version's own
    # historical runs, which predate this field), never retroactively
    # populated. `evaluations.causal_adapter_v2` fails closed when it is
    # missing rather than assuming any particular contract version.
    structured_causal_contract_metadata: dict | None = None


def _values_equal(a, b) -> bool:
    """Equality used by `EvaluationRunSummary`'s summary/detail consistency
    validator (M7.2 final correction pass, Fix 3). `None` is only equal to
    `None` -- a `None` top-level field paired with a numeric detail value (or
    vice versa) is always a mismatch, never coerced. Numeric values (int or
    float, but not bool) are compared with a small, documented
    floating-point tolerance; everything else (dicts, strings) uses exact
    equality."""
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-12)
    return a == b


class EvaluationRunSummary(StrictEvaluationModel):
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

    # Frozen evaluation-only analysis constant (see Fix 4 / evaluations/thresholds.py).
    # No single production confidence threshold exists to adopt instead.
    high_confidence_threshold: float | None = None
    high_confidence_threshold_source: str | None = None

    failure_category_counts: dict[str, int] = Field(default_factory=dict)
    service_breakdown: dict[str, BreakdownMetric] = Field(default_factory=dict)
    category_breakdown: dict[str, BreakdownMetric] | None = None

    evidence_reference_validity: str = NOT_ASSESSABLE
    numeric_provenance_completeness: str = NOT_ASSESSABLE

    is_baseline: bool = False
    baseline_locked: bool = False

    # M7.2 correction pass, Fix 2: replaces the original untyped `dict | None`.
    # Every numerator/denominator/bin-level detail behind the summary rates
    # above (Hit@1 unresolved count, ECE bins, confidence bands, selective
    # accuracy, overconfident failures, per-incident failure-taxonomy tags,
    # ...) is now a fully validated `EvaluationMetricsDetail` -- a field-name
    # typo, missing denominator, or invalid confidence range fails Pydantic
    # validation before it can reach an artifact. `confidence_band_results`
    # and `selective_accuracy_results` (the M7.2-original untyped duplicates of
    # this same data) are removed rather than kept as a second, untyped copy --
    # see `metrics_detail.confidence_bands` / `metrics_detail.selective_accuracy`.
    metrics_detail: EvaluationMetricsDetail | None = None

    @model_validator(mode="after")
    def _validate_summary_consistency(self):
        """M7.2 final correction pass, Fix 3: a malformed summary that
        disagrees with its own `metrics_detail` must never validate -- the
        report/artifact layer trusts this validator, not the other way
        around (`render_report()` is not responsible for detecting
        inconsistencies).

        1. Top-level run-count arithmetic always holds, with or without
           `metrics_detail`.
        2. If `metrics_detail` is absent, nothing further is checked (it is
           optional).
        3. Otherwise, every summary field that duplicates a `metrics_detail`
           value must match it exactly (small float tolerance via
           `_values_equal`); `failure_category_counts`/`service_breakdown`/
           `category_breakdown` must be dict-equal to their `metrics_detail`
           counterparts; and `metrics_detail.root_cause_hit_at_1.denominator`
           must equal `scored_incident_count` (category/retrieval
           denominators are eligibility-dependent and may legitimately
           differ, so they are deliberately not constrained here).
        """
        if self.scored_incident_count + self.evaluation_error_count != self.incident_count:
            raise ValueError(
                f"scored_incident_count ({self.scored_incident_count}) + evaluation_error_count "
                f"({self.evaluation_error_count}) must equal incident_count ({self.incident_count})"
            )

        detail = self.metrics_detail
        if detail is None:
            return self

        scalar_checks = (
            ("root_cause_hit_at_1", self.root_cause_hit_at_1, detail.root_cause_hit_at_1.rate),
            ("category_hit_at_1", self.category_hit_at_1, detail.category_hit_at_1.rate),
            ("retrieval_hit_at_2", self.retrieval_hit_at_2, detail.retrieval_hit_at_2.rate),
            ("evidence_sufficiency_rate", self.evidence_sufficiency_rate, detail.evidence_sufficiency.rate),
            ("escalation_rate", self.escalation_rate, detail.escalation.rate),
            ("tool_success_rate", self.tool_success_rate, detail.tool_success.rate),
            ("average_evidence_rounds", self.average_evidence_rounds, detail.evidence_rounds.average),
            ("median_evidence_rounds", self.median_evidence_rounds, detail.evidence_rounds.median),
            ("maximum_evidence_rounds", self.maximum_evidence_rounds, detail.evidence_rounds.maximum),
            ("p50_latency_ms", self.p50_latency_ms, detail.latency.p50_ms),
            ("p95_latency_ms", self.p95_latency_ms, detail.latency.p95_ms),
            ("brier_score", self.brier_score, detail.brier_score),
            ("expected_calibration_error", self.expected_calibration_error, detail.expected_calibration_error.ece),
            ("confidently_wrong_rate", self.confidently_wrong_rate, detail.confidently_wrong.confidently_wrong_among_scored.rate),
            ("high_confidence_error_rate", self.high_confidence_error_rate, detail.confidently_wrong.wrong_among_high_confidence.rate),
        )
        for field_name, summary_value, detail_value in scalar_checks:
            if not _values_equal(summary_value, detail_value):
                raise ValueError(
                    f"EvaluationRunSummary.{field_name} ({summary_value!r}) does not match its "
                    f"metrics_detail equivalent ({detail_value!r})"
                )

        if self.failure_category_counts != detail.failure_taxonomy.counts:
            raise ValueError(
                "EvaluationRunSummary.failure_category_counts does not match "
                "metrics_detail.failure_taxonomy.counts"
            )
        if self.service_breakdown != detail.service_breakdown:
            raise ValueError(
                "EvaluationRunSummary.service_breakdown does not match metrics_detail.service_breakdown"
            )
        if self.category_breakdown != detail.category_breakdown:
            raise ValueError(
                "EvaluationRunSummary.category_breakdown does not match metrics_detail.category_breakdown"
            )

        if detail.root_cause_hit_at_1.denominator != self.scored_incident_count:
            raise ValueError(
                f"metrics_detail.root_cause_hit_at_1.denominator ({detail.root_cause_hit_at_1.denominator}) "
                f"must equal scored_incident_count ({self.scored_incident_count})"
            )

        return self
