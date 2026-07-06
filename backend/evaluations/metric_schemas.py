"""M7.2 correction pass, Fix 2: typed contracts for every metric payload
persisted on `EvaluationRunSummary.metrics_detail`.

Before this pass, `metrics_detail` was a generic `dict | None` -- a field-name
typo, a missing denominator, an invalid confidence range, or a malformed ECE
bin would all validate silently and could be persisted into an artifact.
Every payload emitted by `evaluations.metrics` / `evaluations.calibration_metrics`
/ `evaluations.provenance` / `evaluations.failure_taxonomy` now has an exact
Pydantic model here, with structural (never semantic) validators: this module
adds no LLM judgment and no new metric formulas -- it only fails closed on
malformed *shape* before that shape can reach an artifact.

Imported by `evaluations.schemas` for `EvaluationMetricsDetail`; imported by
`evaluations.engine` to construct these models from the existing dataclass
metric results. Has no dependency on `app.*`.

M7.2 final correction pass, Fix 2 -- unknown fields are rejected everywhere
----------------------------------------------------------------------------
Pydantic's default (`extra="ignore"`) silently drops a field it doesn't
recognize -- so `RateMetric(numerator=1, denominator=2, rate=0.5, raet=0.7)`
(a typo of `rate`) previously validated with the typo simply discarded. That
contradicts a fail-closed persisted-artifact contract: a field-name typo in
engine code, or a hand-edited/corrupted JSON artifact, should never validate.
Every model in this module -- and, via the same `StrictEvaluationModel` base,
`IncidentEvaluationRecord` / `EvaluationRunSummary` (`evaluations.schemas`) and
`RunMetadata` (`evaluations.artifacts`) -- now sets `model_config =
ConfigDict(extra="forbid")`, and this applies recursively: an unknown field
nested inside `EvaluationMetricsDetail.root_cause_hit_at_1` (for example) fails
exactly the same as an unknown top-level field.
"""

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictEvaluationModel(BaseModel):
    """Shared base for every persisted M7 evaluation model: rejects any field
    not explicitly declared, at every nesting level. Defined here (the
    lowest-level module in the `evaluations` package's typed-model graph) so
    both `evaluations.schemas` and `evaluations.artifacts` can import it
    without a circular import."""

    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------
# Shared rate/count primitives
# ---------------------------------------------------------------------------


class RateMetric(StrictEvaluationModel):
    numerator: int
    denominator: int
    rate: float | None

    @model_validator(mode="after")
    def _validate_rate(self):
        if self.numerator < 0:
            raise ValueError("numerator must be non-negative")
        if self.denominator < 0:
            raise ValueError("denominator must be non-negative")
        if self.numerator > self.denominator:
            raise ValueError(f"numerator ({self.numerator}) exceeds denominator ({self.denominator})")
        if self.denominator == 0:
            if self.rate is not None:
                raise ValueError("rate must be None when denominator is 0")
        else:
            if self.rate is None:
                raise ValueError("rate must not be None when denominator is non-zero")
            if not (0.0 <= self.rate <= 1.0):
                raise ValueError(f"rate {self.rate} outside [0, 1]")
        return self


class RootCauseHitAt1Metric(RateMetric):
    unresolved_count: int

    @model_validator(mode="after")
    def _validate_unresolved_count(self):
        if self.unresolved_count < 0:
            raise ValueError("unresolved_count must be non-negative")
        if self.unresolved_count > self.denominator:
            raise ValueError("unresolved_count cannot exceed denominator")
        return self


class RetrievalHitAt2Metric(RateMetric):
    per_incident: dict[str, bool] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_per_incident_count(self):
        if len(self.per_incident) != self.denominator:
            raise ValueError(
                f"per_incident has {len(self.per_incident)} entries but denominator is {self.denominator}"
            )
        return self


class ToolSuccessMetric(StrictEvaluationModel):
    successful_count: int
    failure_count: int
    denominator: int
    rate: float | None

    @model_validator(mode="after")
    def _validate(self):
        if self.successful_count < 0 or self.failure_count < 0:
            raise ValueError("successful_count/failure_count must be non-negative")
        if self.denominator != self.successful_count + self.failure_count:
            raise ValueError("denominator must equal successful_count + failure_count")
        if self.denominator == 0:
            if self.rate is not None:
                raise ValueError("rate must be None when denominator is 0")
        elif self.rate is None or not (0.0 <= self.rate <= 1.0):
            raise ValueError("rate must be in [0, 1] when denominator is non-zero")
        return self


class EvidenceRoundsMetric(StrictEvaluationModel):
    average: float | None
    median: float | None
    maximum: int | None
    count: int

    @model_validator(mode="after")
    def _validate(self):
        if self.count < 0:
            raise ValueError("count must be non-negative")
        fields = (self.average, self.median, self.maximum)
        if self.count == 0:
            if any(f is not None for f in fields):
                raise ValueError("average/median/maximum must all be None when count is 0")
        else:
            if any(f is None for f in fields):
                raise ValueError("average/median/maximum must all be set when count > 0")
        return self


class LatencyMetric(StrictEvaluationModel):
    p50_ms: float | None
    p95_ms: float | None
    count: int
    policy: str

    @model_validator(mode="after")
    def _validate(self):
        if self.count < 0:
            raise ValueError("count must be non-negative")
        if self.count == 0:
            if self.p50_ms is not None or self.p95_ms is not None:
                raise ValueError("p50_ms/p95_ms must be None when count is 0")
        else:
            if self.p50_ms is None or self.p95_ms is None:
                raise ValueError("p50_ms/p95_ms must be set when count > 0")
            if self.p50_ms < 0 or self.p95_ms < 0:
                raise ValueError("latency values must be non-negative")
        return self


# ---------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------


class _IntervalMixin(StrictEvaluationModel):
    lower_bound: float
    upper_bound: float
    lower_inclusive: bool
    upper_inclusive: bool

    @model_validator(mode="after")
    def _validate_interval(self):
        if not (0.0 <= self.lower_bound <= 1.0) or not (0.0 <= self.upper_bound <= 1.0):
            raise ValueError("interval bounds must be within [0, 1]")
        if self.lower_bound > self.upper_bound:
            raise ValueError(f"lower_bound {self.lower_bound} exceeds upper_bound {self.upper_bound}")
        return self


class ECEBinMetric(_IntervalMixin):
    count: int
    mean_confidence: float
    empirical_accuracy: float
    calibration_gap: float
    weighted_contribution: float

    @model_validator(mode="after")
    def _validate_bin(self):
        if self.count <= 0:
            raise ValueError("a reported ECE bin must have count > 0 (empty bins are omitted)")
        if not (0.0 <= self.mean_confidence <= 1.0):
            raise ValueError("mean_confidence must be within [0, 1]")
        if not (0.0 <= self.empirical_accuracy <= 1.0):
            raise ValueError("empirical_accuracy must be within [0, 1]")
        if self.calibration_gap < 0:
            raise ValueError("calibration_gap must be non-negative")
        if self.weighted_contribution < 0:
            raise ValueError("weighted_contribution must be non-negative")
        return self


class ECEMetric(StrictEvaluationModel):
    ece: float | None
    bins: list[ECEBinMetric] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate(self):
        if not self.bins:
            if self.ece is not None:
                raise ValueError("ece must be None when there are no calibration-eligible bins")
        else:
            if self.ece is None or self.ece < 0:
                raise ValueError("ece must be a non-negative number when bins are present")
        return self


class ConfidenceBandMetric(_IntervalMixin):
    name: str
    count: int
    mean_confidence: float | None
    accuracy: float | None
    confidence_gap: float | None

    @model_validator(mode="after")
    def _validate_band(self):
        if self.count < 0:
            raise ValueError("count must be non-negative")
        fields = (self.mean_confidence, self.accuracy, self.confidence_gap)
        if self.count == 0:
            if any(f is not None for f in fields):
                raise ValueError("mean_confidence/accuracy/confidence_gap must be None when count is 0")
        else:
            if any(f is None for f in fields):
                raise ValueError("mean_confidence/accuracy/confidence_gap must be set when count > 0")
            if not (0.0 <= self.mean_confidence <= 1.0):
                raise ValueError("mean_confidence must be within [0, 1]")
            if not (0.0 <= self.accuracy <= 1.0):
                raise ValueError("accuracy must be within [0, 1]")
            if self.confidence_gap < 0:
                raise ValueError("confidence_gap must be non-negative")
        return self


class SelectiveAccuracyMetric(StrictEvaluationModel):
    cutoff: float
    selected_count: int
    coverage: float | None
    selected_accuracy: float | None
    correct_count: int

    @model_validator(mode="after")
    def _validate(self):
        if not (0.0 <= self.cutoff <= 1.0):
            raise ValueError("cutoff must be within [0, 1]")
        if self.selected_count < 0:
            raise ValueError("selected_count must be non-negative")
        if self.correct_count < 0:
            raise ValueError("correct_count must be non-negative")
        if self.correct_count > self.selected_count:
            raise ValueError("correct_count cannot exceed selected_count")
        if self.selected_count == 0:
            if self.selected_accuracy is not None:
                raise ValueError("selected_accuracy must be None when selected_count is 0")
        elif self.selected_accuracy is None or not (0.0 <= self.selected_accuracy <= 1.0):
            raise ValueError("selected_accuracy must be within [0, 1] when selected_count > 0")
        if self.coverage is not None and not (0.0 <= self.coverage <= 1.0):
            raise ValueError("coverage must be within [0, 1]")
        return self


class ConfidentlyWrongRate(RateMetric):
    pass


class ConfidentlyWrongMetric(StrictEvaluationModel):
    threshold: float
    confidently_wrong_among_scored: ConfidentlyWrongRate
    wrong_among_high_confidence: ConfidentlyWrongRate

    @model_validator(mode="after")
    def _validate(self):
        if not (0.0 <= self.threshold <= 1.0):
            raise ValueError("threshold must be within [0, 1]")
        return self


class OverconfidentFailureMetric(StrictEvaluationModel):
    incident_id: str
    expected_root_cause_label: str
    predicted_root_cause_label: str
    root_cause_normalization_provenance: str
    deterministic_confidence: float
    retrieval_hit_at_2: bool | None
    evidence_sufficient: bool | None
    tool_failure_count: int
    failure_categories: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate(self):
        if not (0.0 <= self.deterministic_confidence <= 1.0):
            raise ValueError("deterministic_confidence must be within [0, 1]")
        if self.tool_failure_count < 0:
            raise ValueError("tool_failure_count must be non-negative")
        return self


# ---------------------------------------------------------------------------
# Breakdowns / taxonomy / provenance
# ---------------------------------------------------------------------------


class BreakdownMetric(StrictEvaluationModel):
    incident_count: int
    correct_count: int
    accuracy: float | None

    @model_validator(mode="after")
    def _validate(self):
        if self.incident_count < 0 or self.correct_count < 0:
            raise ValueError("incident_count/correct_count must be non-negative")
        if self.correct_count > self.incident_count:
            raise ValueError("correct_count cannot exceed incident_count")
        if self.incident_count == 0:
            if self.accuracy is not None:
                raise ValueError("accuracy must be None when incident_count is 0")
        elif self.accuracy is None or not (0.0 <= self.accuracy <= 1.0):
            raise ValueError("accuracy must be within [0, 1] when incident_count > 0")
        return self


class FailureTaxonomyMetric(StrictEvaluationModel):
    counts: dict[str, int] = Field(default_factory=dict)
    by_incident: dict[str, list[str]] = Field(default_factory=dict)
    restricted: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate(self):
        if any(v < 0 for v in self.counts.values()):
            raise ValueError("failure-taxonomy counts must be non-negative")
        return self


class ConsistencyViolationMetric(StrictEvaluationModel):
    incident_id: str
    reason: str


class MissingEvidenceMetric(StrictEvaluationModel):
    total_missing_evidence_count: int
    incidents_with_missing_evidence: list[str] = Field(default_factory=list)
    missing_evidence_descriptions: str

    @model_validator(mode="after")
    def _validate(self):
        if self.total_missing_evidence_count < 0:
            raise ValueError("total_missing_evidence_count must be non-negative")
        return self


# ---------------------------------------------------------------------------
# The complete, fully-typed metrics-detail payload
# ---------------------------------------------------------------------------


class EvaluationMetricsDetail(StrictEvaluationModel):
    root_cause_hit_at_1: RootCauseHitAt1Metric
    category_hit_at_1: RateMetric
    retrieval_hit_at_2: RetrievalHitAt2Metric
    evidence_sufficiency: RateMetric
    escalation: RateMetric
    tool_success: ToolSuccessMetric
    evidence_rounds: EvidenceRoundsMetric
    latency: LatencyMetric
    confidence_contract_violations: list[str] = Field(default_factory=list)
    brier_score: float | None
    expected_calibration_error: ECEMetric
    confidence_bands: list[ConfidenceBandMetric] = Field(default_factory=list)
    selective_accuracy: list[SelectiveAccuracyMetric] = Field(default_factory=list)
    confidently_wrong: ConfidentlyWrongMetric
    overconfident_failures: list[OverconfidentFailureMetric] = Field(default_factory=list)
    failure_taxonomy: FailureTaxonomyMetric
    evidence_reference_validity_rule: str
    supported_contradicted_violations: list[ConsistencyViolationMetric] = Field(default_factory=list)
    missing_evidence_summary: MissingEvidenceMetric
    # M7.2 final correction pass, Fix 3: the canonical, typed home for these
    # breakdowns. `EvaluationRunSummary.service_breakdown`/`.category_breakdown`
    # are top-level copies retained for backward-compatible/at-a-glance access;
    # `EvaluationRunSummary`'s own `model_validator` enforces they are exactly
    # equal to these fields whenever `metrics_detail` is present, so the two
    # copies can never silently disagree.
    service_breakdown: dict[str, BreakdownMetric] = Field(default_factory=dict)
    category_breakdown: dict[str, BreakdownMetric] | None = None

    @model_validator(mode="after")
    def _validate_brier(self):
        if self.brier_score is not None and not (0.0 <= self.brier_score <= 1.0):
            raise ValueError("brier_score must be within [0, 1] when present")
        return self
