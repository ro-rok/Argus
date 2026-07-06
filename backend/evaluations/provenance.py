"""M7.2 Phase 5: structural provenance checks.

Implements only the checks ARGUS_E2E_EVALUATION_V1.md Section 8 ("Assessability")
actually marked assessable, at exactly the granularity the frozen M7.1
`IncidentEvaluationRecord` schema (`evaluations.schemas`) exposes. Where that
table says "not assessable" or "not available", this module reproduces that
sentinel and documents why -- it never infers a stable reference, a claim-level
identifier, or a numeric observation from free-text prose to manufacture an
assessable-looking result.
"""

from dataclasses import dataclass

from evaluations.schemas import NOT_ASSESSABLE, IncidentEvaluationRecord

EVIDENCE_REFERENCE_VALIDITY_RULE = (
    "IncidentEvaluationRecord (frozen M7.1 schema) carries no stable claim-to-"
    "evidence-item identifier field -- supported_claims/contradicted_claims are "
    "free-text strings on the underlying IncidentState (see "
    "app.agent.investigation.schemas.EvidenceValidationResult), and the typed "
    "evaluation record only carries their counts. Per "
    "ARGUS_E2E_EVALUATION_V1.md Section 8, this is 'not_assessable' -- inferring "
    "a reference from prose would not be a deterministic structural check."
)


def evidence_reference_validity(records: list[IncidentEvaluationRecord]) -> str:
    """Always `not_assessable` given the current schema -- see
    EVIDENCE_REFERENCE_VALIDITY_RULE. Accepts `records` for a stable call shape
    consistent with the other aggregation functions in this module, even though
    the current answer does not depend on their contents."""
    del records  # not_assessable regardless of record contents; see docstring
    return NOT_ASSESSABLE


@dataclass(frozen=True)
class ConsistencyViolation:
    incident_id: str
    reason: str


def supported_contradicted_consistency(records: list[IncidentEvaluationRecord]) -> list[ConsistencyViolation]:
    """Evaluated at the only granularity the schema supports: non-negative
    integer counts. Deliberately does NOT assume `supported_evidence_count` and
    `contradicted_evidence_count` are mutually exclusive at a document level --
    the underlying evidence is claim-specific (a hypothesis can simultaneously
    have some claims supported and others contradicted), so no
    document-level-exclusivity rule is imposed here."""
    violations = []
    for record in records:
        if record.supported_evidence_count < 0:
            violations.append(ConsistencyViolation(record.incident_id, "supported_evidence_count is negative"))
        if record.contradicted_evidence_count < 0:
            violations.append(ConsistencyViolation(record.incident_id, "contradicted_evidence_count is negative"))
        if record.missing_evidence_count < 0:
            violations.append(ConsistencyViolation(record.incident_id, "missing_evidence_count is negative"))
    return violations


@dataclass(frozen=True)
class MissingEvidenceSummary:
    total_missing_evidence_count: int
    incidents_with_missing_evidence: list[str]
    missing_evidence_descriptions: str  # NOT_AVAILABLE sentinel string, see docstring

    def as_dict(self) -> dict:
        return {
            "total_missing_evidence_count": self.total_missing_evidence_count,
            "incidents_with_missing_evidence": self.incidents_with_missing_evidence,
            "missing_evidence_descriptions": self.missing_evidence_descriptions,
        }


def missing_evidence_summary(records: list[IncidentEvaluationRecord]) -> MissingEvidenceSummary:
    """Preserves what the frozen schema actually carries -- `missing_evidence_count`
    (an int) per record. `IncidentEvaluationRecord` has no
    `missing_evidence_descriptions` field (only the underlying, untyped
    `IncidentState.missing_evidence` free-text list would have that, and it is
    not part of this typed record) -- reported as `not_available` rather than
    fabricated from prose."""
    from evaluations.schemas import NOT_AVAILABLE

    with_missing = sorted(r.incident_id for r in records if r.missing_evidence_count > 0)
    return MissingEvidenceSummary(
        total_missing_evidence_count=sum(r.missing_evidence_count for r in records),
        incidents_with_missing_evidence=with_missing,
        missing_evidence_descriptions=NOT_AVAILABLE,
    )


# ---------------------------------------------------------------------------
# Numeric provenance completeness
# ---------------------------------------------------------------------------
#
# `app.domain.metrics.MetricObservation` is a real, structured production type
# (metric_name, metric_semantic, value, unit, service, source_tool,
# source_args) -- but per ARGUS_E2E_EVALUATION_V1.md Section 8, it is "not
# assessable within [the M7] boundary": it is only ever populated by
# `verify_recovery_node` (via `build_metric_observation()`), which sits outside
# the frozen M7 execution boundary on every scored path (Section 5). No
# `IncidentEvaluationRecord` field carries `MetricObservation` data.
#
# `numeric_provenance_completeness_rate()` below is a pure, fully-testable
# function over an explicit list of `MetricObservation`-shaped inputs, proven
# correct in isolation with synthetic instances of the real dataclass -- so the
# logic is ready and verified for a future evaluator version if the execution
# boundary ever moves. `aggregate_numeric_provenance_completeness()` is the
# function actually wired into this pass's run summary, and it always returns
# `not_assessable`, matching `EvaluationRunSummary.numeric_provenance_completeness`'s
# frozen default -- because no scored record in this pass's boundary carries
# any observations to evaluate. This is not a fabricated completeness rate.


def _is_complete_observation(observation) -> bool:
    """A `MetricObservation` is complete when it has: a metric semantic, a
    unit, a numeric value, a source tool, and (where the production contract
    includes them -- it always does, `source_args` defaults to `{}`) source
    arguments. `source_args == {}` is complete (no arguments is a valid,
    fully-specified call), only `None` is incomplete."""
    return (
        observation.metric_semantic is not None
        and bool(observation.unit)
        and observation.value is not None
        and bool(observation.source_tool)
        and observation.source_args is not None
    )


def numeric_provenance_completeness_rate(observations: list) -> dict:
    """Pure function over `MetricObservation`-shaped objects. Not wired into
    any scored record in this pass -- see the module-level note above."""
    if not observations:
        return {"valid_count": 0, "incomplete_count": 0, "denominator": 0, "completeness_rate": None}
    valid = sum(1 for o in observations if _is_complete_observation(o))
    incomplete = len(observations) - valid
    return {
        "valid_count": valid,
        "incomplete_count": incomplete,
        "denominator": len(observations),
        "completeness_rate": valid / len(observations),
    }


def aggregate_numeric_provenance_completeness(records: list[IncidentEvaluationRecord]) -> str:
    """Always `not_assessable` in this pass -- see the module-level note above."""
    del records
    return NOT_ASSESSABLE
