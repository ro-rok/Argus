"""M7.4 comparison benchmark: pure aggregation tying `causal_adapter` output
to each record's already-computed V1 free-text score into one paired
comparison result. No I/O, no provider call -- takes an already-scored
`list[IncidentEvaluationRecord]` and returns a result.
"""

from dataclasses import dataclass, field

from evaluations.causal_adapter import CausalAdapterResult, map_to_v1_label
from evaluations.schemas import IncidentEvaluationRecord

PAIRED_CATEGORIES = (
    "both_correct",
    "both_wrong",
    "v1_correct_structured_wrong",
    "v1_wrong_structured_correct",
    "v1_unresolved_structured_resolved",
    "structured_unresolved",
    "structured_invalid_or_degraded",
    "evaluation_error_excluded",
)

_ALL_SEMANTIC_FIELDS = ("component", "mechanism", "trigger", "dependency", "consequence")


@dataclass(frozen=True)
class PerIncidentComparison:
    incident_id: str
    v1_state: str  # "correct" | "wrong_resolved" | "unresolved"
    structured_state: str  # "correct" | "wrong_resolved" | "unresolved" | "invalid_or_degraded"
    category: str
    adapter_result: CausalAdapterResult


@dataclass(frozen=True)
class StructuredMetrics:
    scored_incident_count: int
    root_cause_hit_at_1: float | None
    unresolved_count: int
    ambiguous_count: int
    invalid_or_degraded_count: int
    field_completeness_rate: float | None
    grounding_valid_rate: float | None
    per_field_availability: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class ComparisonResult:
    per_incident: list[PerIncidentComparison]
    structured_metrics: StructuredMetrics
    paired_category_counts: dict[str, int]


def _v1_state(record: IncidentEvaluationRecord) -> str:
    if record.root_cause_normalization_provenance == "unresolved":
        return "unresolved"
    return "correct" if record.root_cause_correct else "wrong_resolved"


def _structured_state(record: IncidentEvaluationRecord, adapter_result: CausalAdapterResult) -> str:
    """Checked in this order deliberately: a record with no usable structured
    hypothesis at all (never produced, or status outside ok/grounding_invalid)
    is always "invalid_or_degraded" -- checking `adapter_result.provenance`
    first would misclassify it as merely "unresolved" (which
    `map_to_v1_label()` always returns when the hypothesis is absent), hiding
    the distinct "never produced a usable structured object" failure mode."""
    if not record.structured_causal_hypothesis or record.structured_causal_status not in ("ok", "grounding_invalid"):
        return "invalid_or_degraded"
    if adapter_result.provenance in ("unresolved", "ambiguous"):
        return "unresolved"
    return "correct" if adapter_result.predicted_root_cause_label == record.expected_root_cause_label else "wrong_resolved"


def _category(record: IncidentEvaluationRecord, v1_state: str, structured_state: str) -> str:
    """v1_state == "unresolved" is checked first and exclusively -- it must
    never fall into the "wrong" branches below, since "unresolved" and
    "wrong_resolved" are deliberately distinct V1 states."""
    if record.evaluation_errors:
        return "evaluation_error_excluded"
    if v1_state == "unresolved":
        if structured_state in ("correct", "wrong_resolved"):
            return "v1_unresolved_structured_resolved"
        if structured_state == "unresolved":
            return "structured_unresolved"
        return "structured_invalid_or_degraded"
    if v1_state == "correct" and structured_state == "correct":
        return "both_correct"
    if v1_state == "correct" and structured_state != "correct":
        return "v1_correct_structured_wrong"
    if v1_state == "wrong_resolved" and structured_state == "correct":
        return "v1_wrong_structured_correct"
    if v1_state == "wrong_resolved" and structured_state == "wrong_resolved":
        return "both_wrong"
    if structured_state == "unresolved":
        return "structured_unresolved"
    return "structured_invalid_or_degraded"


def compute_comparison(records: list[IncidentEvaluationRecord], *, root_cause_rules: dict | None = None) -> ComparisonResult:
    per_incident: list[PerIncidentComparison] = []
    for record in records:
        adapter_result = map_to_v1_label(record, root_cause_rules=root_cause_rules)
        v1_state = _v1_state(record)
        structured_state = _structured_state(record, adapter_result)
        category = _category(record, v1_state, structured_state)
        per_incident.append(PerIncidentComparison(
            incident_id=record.incident_id, v1_state=v1_state, structured_state=structured_state,
            category=category, adapter_result=adapter_result,
        ))

    scored = [pc for pc in per_incident if pc.category != "evaluation_error_excluded"]
    scored_count = len(scored)

    correct_count = sum(1 for pc in scored if pc.structured_state == "correct")
    root_cause_hit_at_1 = (correct_count / scored_count) if scored_count else None

    unresolved_count = sum(1 for pc in scored if pc.adapter_result.provenance == "unresolved")
    ambiguous_count = sum(1 for pc in scored if pc.adapter_result.provenance == "ambiguous")
    invalid_or_degraded_count = sum(1 for pc in scored if pc.structured_state == "invalid_or_degraded")

    completeness_values = [len(pc.adapter_result.matched_semantic_fields) / len(_ALL_SEMANTIC_FIELDS) for pc in scored]
    field_completeness_rate = (sum(completeness_values) / len(completeness_values)) if completeness_values else None

    grounded_eligible = [pc for pc in scored if pc.adapter_result.predicted_root_cause_label != "unresolved" or pc.adapter_result.matched_semantic_fields]
    grounding_valid_rate = (
        sum(1 for pc in grounded_eligible if pc.adapter_result.grounding_valid) / len(grounded_eligible) if grounded_eligible else None
    )

    per_field_availability = {
        f: (sum(1 for pc in scored if f in pc.adapter_result.matched_semantic_fields) / scored_count if scored_count else 0.0)
        for f in _ALL_SEMANTIC_FIELDS
    }

    structured_metrics = StructuredMetrics(
        scored_incident_count=scored_count,
        root_cause_hit_at_1=root_cause_hit_at_1,
        unresolved_count=unresolved_count,
        ambiguous_count=ambiguous_count,
        invalid_or_degraded_count=invalid_or_degraded_count,
        field_completeness_rate=field_completeness_rate,
        grounding_valid_rate=grounding_valid_rate,
        per_field_availability=per_field_availability,
    )

    counts = {category: 0 for category in PAIRED_CATEGORIES}
    for pc in per_incident:
        counts[pc.category] += 1

    return ComparisonResult(per_incident=per_incident, structured_metrics=structured_metrics, paired_category_counts=counts)
