"""M7.2 Phase 2 + Phase 4: objective scoring and operational aggregations.

Every function here is a pure function over a list of frozen, already-scored
`IncidentEvaluationRecord` instances (`evaluations.schemas`) -- it does not
invoke the production graph, any provider, or any live infrastructure, and it
does not read or mutate the frozen normalization rules or manifest.

Denominator convention (frozen for this pass, applied consistently below):
a record is "scored" when `record.evaluation_errors` is empty -- i.e. no fatal
evaluation failure prevented a prediction from being produced. This matches
ARGUS_E2E_EVALUATION_V1.md Fix 2's denominator rule: an `unresolved` normalized
prediction still counts (and counts as a miss), only a genuine fatal failure
excludes a record from these accuracy denominators.
"""

from dataclasses import dataclass
from statistics import mean, median

from evaluations.normalization import UNRESOLVED
from evaluations.schemas import IncidentEvaluationRecord


def scored_records(records: list[IncidentEvaluationRecord]) -> list[IncidentEvaluationRecord]:
    """Records that completed without a fatal evaluation error -- the shared
    denominator population for accuracy-style metrics in this module."""
    return [r for r in records if not r.evaluation_errors]


@dataclass(frozen=True)
class RateResult:
    numerator: int
    denominator: int
    rate: float | None  # None only when denominator == 0 -- explicit, not a fabricated 0.0

    def as_dict(self) -> dict:
        return {"numerator": self.numerator, "denominator": self.denominator, "rate": self.rate}


def _rate(numerator: int, denominator: int) -> RateResult:
    return RateResult(numerator=numerator, denominator=denominator, rate=(numerator / denominator) if denominator else None)


# ---------------------------------------------------------------------------
# Phase 2: objective scoring
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RootCauseHitAt1Result:
    numerator: int
    denominator: int
    rate: float | None
    unresolved_count: int

    def as_dict(self) -> dict:
        return {
            "numerator": self.numerator,
            "denominator": self.denominator,
            "rate": self.rate,
            "unresolved_count": self.unresolved_count,
        }


def root_cause_hit_at_1(records: list[IncidentEvaluationRecord]) -> RootCauseHitAt1Result:
    """Root-cause Hit@1 (PRIMARY metric). Denominator: all scored incidents.
    An `unresolved` normalized prediction remains in the denominator and counts
    as incorrect -- it is never subtracted out."""
    denom = scored_records(records)
    numerator = sum(1 for r in denom if r.root_cause_correct is True)
    unresolved_count = sum(1 for r in denom if r.root_cause_normalization_provenance == UNRESOLVED)
    rate_result = _rate(numerator, len(denom))
    return RootCauseHitAt1Result(numerator=numerator, denominator=len(denom), rate=rate_result.rate, unresolved_count=unresolved_count)


@dataclass(frozen=True)
class CategoryHitAt1Result:
    numerator: int
    denominator: int
    rate: float | None

    def as_dict(self) -> dict:
        return {"numerator": self.numerator, "denominator": self.denominator, "rate": self.rate}


def category_hit_at_1(records: list[IncidentEvaluationRecord]) -> CategoryHitAt1Result:
    """Category Hit@1 (SECONDARY metric -- never the headline). Denominator:
    scored records where category scoring was actually performed
    (`category_correct is not None`), since category scoring is optional per
    record (some callers may not supply an expected category label)."""
    denom = [r for r in scored_records(records) if r.category_correct is not None]
    numerator = sum(1 for r in denom if r.category_correct is True)
    rate_result = _rate(numerator, len(denom))
    return CategoryHitAt1Result(numerator=numerator, denominator=len(denom), rate=rate_result.rate)


@dataclass(frozen=True)
class RetrievalHitAt2Result:
    numerator: int
    denominator: int
    rate: float | None
    per_incident: dict[str, bool]

    def as_dict(self) -> dict:
        return {
            "numerator": self.numerator,
            "denominator": self.denominator,
            "rate": self.rate,
            "per_incident": self.per_incident,
        }


def retrieval_hit_at_2(records: list[IncidentEvaluationRecord]) -> RetrievalHitAt2Result:
    """Retrieval Hit@2 against the frozen manifest's expected-section contract.
    Kept independent of root-cause correctness -- a record's `retrieval_hit_at_2`
    field is expected to already be populated by whoever built the record (the
    manifest's `relevant_runbook_section` vs. the retrieved sections), per
    ARGUS_E2E_EVALUATION_V1.md. Denominator: scored records where this field was
    actually computed (`is not None`); a record that errored before retrieval
    ran correctly falls out via the same evaluation_errors gate."""
    denom = [r for r in scored_records(records) if r.retrieval_hit_at_2 is not None]
    numerator = sum(1 for r in denom if r.retrieval_hit_at_2)
    per_incident = {r.incident_id: bool(r.retrieval_hit_at_2) for r in denom}
    rate_result = _rate(numerator, len(denom))
    return RetrievalHitAt2Result(numerator=numerator, denominator=len(denom), rate=rate_result.rate, per_incident=per_incident)


@dataclass(frozen=True)
class BreakdownEntry:
    incident_count: int
    correct_count: int
    accuracy: float | None

    def as_dict(self) -> dict:
        return {"incident_count": self.incident_count, "correct_count": self.correct_count, "accuracy": self.accuracy}


def service_breakdown(records: list[IncidentEvaluationRecord]) -> dict[str, BreakdownEntry]:
    """Root-cause Hit@1 broken down by real `service` (a pre-existing structured
    field on every record) -- scored records only."""
    result: dict[str, list[IncidentEvaluationRecord]] = {}
    for record in scored_records(records):
        result.setdefault(record.service, []).append(record)
    return {
        service: BreakdownEntry(
            incident_count=len(group),
            correct_count=sum(1 for r in group if r.root_cause_correct is True),
            accuracy=_rate(sum(1 for r in group if r.root_cause_correct is True), len(group)).rate,
        )
        for service, group in sorted(result.items())
    }


def category_breakdown(records: list[IncidentEvaluationRecord]) -> dict[str, BreakdownEntry] | None:
    """Root-cause Hit@1 broken down by real `category` (State-B manifest
    metadata, confirmed real by M7.1 -- see ARGUS_E2E_EVALUATION_V1.md Fix 1).
    Returns None (not an empty dict) when no scored record carries a category,
    so a caller can distinguish "no data" from "zero incidents scored"."""
    denom = scored_records(records)
    if not any(r.category for r in denom):
        return None
    result: dict[str, list[IncidentEvaluationRecord]] = {}
    for record in denom:
        if record.category:
            result.setdefault(record.category, []).append(record)
    return {
        category: BreakdownEntry(
            incident_count=len(group),
            correct_count=sum(1 for r in group if r.root_cause_correct is True),
            accuracy=_rate(sum(1 for r in group if r.root_cause_correct is True), len(group)).rate,
        )
        for category, group in sorted(result.items())
    }


# ---------------------------------------------------------------------------
# Phase 4: operational aggregations
# ---------------------------------------------------------------------------


def evidence_sufficiency_rate(records: list[IncidentEvaluationRecord]) -> RateResult:
    denom = scored_records(records)
    numerator = sum(1 for r in denom if r.evidence_sufficient is True)
    return _rate(numerator, len(denom))


def escalation_rate(records: list[IncidentEvaluationRecord]) -> RateResult:
    denom = scored_records(records)
    numerator = sum(1 for r in denom if r.escalation_status is True)
    return _rate(numerator, len(denom))


@dataclass(frozen=True)
class ToolSuccessResult:
    successful_count: int
    failure_count: int
    denominator: int
    rate: float | None

    def as_dict(self) -> dict:
        return {
            "successful_count": self.successful_count,
            "failure_count": self.failure_count,
            "denominator": self.denominator,
            "rate": self.rate,
        }


def tool_success_rate(records: list[IncidentEvaluationRecord]) -> ToolSuccessResult:
    """successful executed tool calls / all executed tool calls, summed across
    scored records. A record that executed zero tools contributes 0/0 and is
    simply excluded from the sum (nothing to succeed or fail)."""
    denom = scored_records(records)
    successful = sum(r.tool_success_count for r in denom)
    failed = sum(r.tool_failure_count for r in denom)
    total = successful + failed
    rate_result = _rate(successful, total)
    return ToolSuccessResult(successful_count=successful, failure_count=failed, denominator=total, rate=rate_result.rate)


@dataclass(frozen=True)
class EvidenceRoundsResult:
    average: float | None
    median: float | None
    maximum: int | None
    count: int

    def as_dict(self) -> dict:
        return {"average": self.average, "median": self.median, "maximum": self.maximum, "count": self.count}


def evidence_round_stats(records: list[IncidentEvaluationRecord]) -> EvidenceRoundsResult:
    """Empty-input behavior is explicit: zero scored records -> all statistics
    are `None`, never a fabricated 0."""
    values = [r.evidence_rounds for r in scored_records(records)]
    if not values:
        return EvidenceRoundsResult(average=None, median=None, maximum=None, count=0)
    return EvidenceRoundsResult(average=mean(values), median=median(values), maximum=max(values), count=len(values))


@dataclass(frozen=True)
class LatencyPercentileResult:
    p50_ms: float | None
    p95_ms: float | None
    count: int
    policy: str = "linear_interpolation_nearest_neighbors"

    def as_dict(self) -> dict:
        return {"p50_ms": self.p50_ms, "p95_ms": self.p95_ms, "count": self.count, "policy": self.policy}


def _percentile(sorted_values: list[float], percentile: float) -> float:
    """Linear-interpolation percentile (the same method NumPy calls `"linear"`,
    its default): rank = percentile/100 * (n - 1), then interpolate between the
    two bracketing sorted values. Deterministic, documented, used consistently
    for both P50 and P95 -- never a different policy per caller."""
    n = len(sorted_values)
    if n == 1:
        return sorted_values[0]
    rank = (percentile / 100.0) * (n - 1)
    lower_index = int(rank)
    upper_index = min(lower_index + 1, n - 1)
    fraction = rank - lower_index
    return sorted_values[lower_index] + (sorted_values[upper_index] - sorted_values[lower_index]) * fraction


def latency_percentiles(records: list[IncidentEvaluationRecord]) -> LatencyPercentileResult:
    """P50/P95 over `investigation_latency_ms` across scored records that
    actually have a latency measurement. Empty input -> both percentiles are
    `None` (documented explicitly, never 0.0)."""
    values = sorted(r.investigation_latency_ms for r in scored_records(records) if r.investigation_latency_ms is not None)
    if not values:
        return LatencyPercentileResult(p50_ms=None, p95_ms=None, count=0)
    return LatencyPercentileResult(p50_ms=_percentile(values, 50), p95_ms=_percentile(values, 95), count=len(values))
