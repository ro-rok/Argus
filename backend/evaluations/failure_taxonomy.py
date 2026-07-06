"""M7.2 Phase 6: deterministic failure taxonomy.

Every category below is a pure, deterministic rule over
`IncidentEvaluationRecord` (`evaluations.schemas`) fields -- no LLM judge, no
semantic interpretation, no regex over `raw_hypothesis_text` prose. Multiple
categories may apply to the same incident (they are independent boolean rules,
not a mutually-exclusive partition) -- but only within their own eligibility
domain (see the M7.2 correction pass, Fix 4, below).

`wrong_tool_selection` and `correct_hypothesis_bad_action` are restricted: per
ARGUS_E2E_EVALUATION_V1.md Section 8, the golden dataset has no objective
expected-tool or expected-action contract, so both are always reported as
`not_assessed` (the frozen schema's own sentinel default for these two fields)
rather than a fabricated category.

Category eligibility domains (M7.2 correction pass, Fix 4)
------------------------------------------------------------
Original defect: a record whose evaluation failed *before* a hypothesis was
ever produced (e.g. a provider outage) could still be tagged
`prediction_unresolved` or `unsupported_hypothesis` -- both are judgments about
the *quality* of a hypothesis that was never actually produced, which
conflates "no prediction was made" with "a prediction was made and it was
bad/unresolved". Three domains, each with its own eligibility gate:

* **Execution/evaluator failure** (`provider_failure`, `evaluation_failure`):
  may apply to ANY record, including fatal ones with no hypothesis -- these
  categories describe the failure to produce a result at all.
* **Prediction-quality** (`prediction_unresolved`, `wrong_root_cause`,
  `confidently_wrong`, `unsupported_hypothesis`): gated on
  `has_successful_hypothesis(record)` -- a hypothesis must have genuinely been
  produced (no fatal evaluation error, `raw_hypothesis_text` present,
  `root_cause_correct` resolved to a real boolean) before any of these can
  apply. A fatal record can never receive one of these four.
* **Investigation-quality** (`retrieval_miss`, `tool_execution_failure`,
  `insufficient_evidence`, `expected_live_state_limitation`): each gated on
  its own stage having actually been reached/computed --
  `retrieval_miss` only when `retrieval_hit_at_2 is not None`,
  `tool_execution_failure` only when a tool call was actually attempted
  (`tool_success_count + tool_failure_count > 0`),
  `insufficient_evidence` only when `evidence_sufficient is not None`,
  `expected_live_state_limitation` only when the round cap was reached
  (`evidence_rounds >= 3`) AND insufficiency is explicit (`evidence_sufficient
  is False`, not `None`).
"""

from dataclasses import dataclass

from evaluations.normalization import UNRESOLVED
from evaluations.schemas import NOT_ASSESSED
from evaluations.schemas import IncidentEvaluationRecord
from evaluations.thresholds import HIGH_CONFIDENCE_THRESHOLD

# Deterministic, structured-field keyword check -- these strings are matched
# against `evaluation_errors` entries, which are short controlled error codes
# produced by the evaluator/production error path (e.g. "groq_provider_error"),
# never against free-text hypothesis prose. This is the same category of
# substring matching the frozen normalizer already uses, applied to a
# different, narrower field.
_PROVIDER_FAILURE_KEYWORDS = ("provider", "groq", "openai", "llm_failover", "rate_limit")

CATEGORY_RULES: dict[str, str] = {
    "retrieval_miss": "[investigation-quality; eligible only when retrieval_hit_at_2 is not None] retrieval_hit_at_2 is False",
    "prediction_unresolved": "[prediction-quality; eligible only when has_successful_hypothesis(record)] root_cause_normalization_provenance == 'unresolved'",
    "wrong_root_cause": "[prediction-quality; eligible only when has_successful_hypothesis(record)] root_cause_correct is False",
    "tool_execution_failure": "[investigation-quality; eligible only when a tool call was actually attempted] tool_success_count + tool_failure_count > 0 and tool_failure_count > 0",
    "insufficient_evidence": "[investigation-quality; eligible only when evidence_sufficient is not None] evidence_sufficient is False",
    "unsupported_hypothesis": "[prediction-quality; eligible only when has_successful_hypothesis(record)] supported_evidence_count == 0",
    "confidently_wrong": f"[prediction-quality; eligible only when has_successful_hypothesis(record)] deterministic_confidence is not None and >= {HIGH_CONFIDENCE_THRESHOLD} and root_cause_correct is False",
    "provider_failure": f"[execution/evaluator failure; may apply to fatal records with no hypothesis] any evaluation_errors entry contains one of {_PROVIDER_FAILURE_KEYWORDS!r} (case-insensitive substring)",
    "evaluation_failure": "[execution/evaluator failure; may apply to fatal records with no hypothesis] evaluation_errors is non-empty",
    "expected_live_state_limitation": (
        "[investigation-quality; eligible only when the round cap was reached and "
        "insufficiency is explicit] evidence_rounds >= 3 and evidence_sufficient is "
        "False -- the investigation exhausted the accepted 3-round "
        "evidence-gathering cap (app.agent.investigation.routing.route_after_confidence's "
        "evidence_rounds >= 3 branch) without reaching sufficiency; a proxy for "
        "'more real-time signal than static evidence gathering could supply in the "
        "allotted rounds', not a fabricated semantic judgment"
    ),
}

RESTRICTED_CATEGORIES = ("wrong_tool_selection", "correct_hypothesis_bad_action")


def has_successful_hypothesis(record: IncidentEvaluationRecord) -> bool:
    """M7.2 correction pass, Fix 4: a hypothesis was genuinely produced --
    no fatal evaluation error prevented it, free-text hypothesis prose exists,
    and root-cause scoring actually ran (`root_cause_correct` resolved to a
    real boolean, not `None`). Gates every prediction-quality category so a
    fatal record (e.g. a provider outage before any hypothesis was generated)
    can never be tagged as if a bad *prediction* had been made."""
    return (
        not record.evaluation_errors
        and record.raw_hypothesis_text is not None
        and record.root_cause_correct is not None
    )


def _retrieval_miss(record: IncidentEvaluationRecord) -> bool:
    return record.retrieval_hit_at_2 is False


def _prediction_unresolved(record: IncidentEvaluationRecord) -> bool:
    return has_successful_hypothesis(record) and record.root_cause_normalization_provenance == UNRESOLVED


def _wrong_root_cause(record: IncidentEvaluationRecord) -> bool:
    return has_successful_hypothesis(record) and record.root_cause_correct is False


def _tool_execution_failure(record: IncidentEvaluationRecord) -> bool:
    tool_execution_reached = (record.tool_success_count + record.tool_failure_count) > 0
    return tool_execution_reached and record.tool_failure_count > 0


def _insufficient_evidence(record: IncidentEvaluationRecord) -> bool:
    return record.evidence_sufficient is False


def _unsupported_hypothesis(record: IncidentEvaluationRecord) -> bool:
    return has_successful_hypothesis(record) and record.supported_evidence_count == 0


def _confidently_wrong(record: IncidentEvaluationRecord, threshold: float) -> bool:
    return (
        has_successful_hypothesis(record)
        and record.deterministic_confidence is not None
        and record.deterministic_confidence >= threshold
        and record.root_cause_correct is False
    )


def _provider_failure(record: IncidentEvaluationRecord) -> bool:
    return any(keyword in error.lower() for error in record.evaluation_errors for keyword in _PROVIDER_FAILURE_KEYWORDS)


def _evaluation_failure(record: IncidentEvaluationRecord) -> bool:
    return bool(record.evaluation_errors)


def _expected_live_state_limitation(record: IncidentEvaluationRecord) -> bool:
    return record.evidence_rounds >= 3 and record.evidence_sufficient is False


def classify(record: IncidentEvaluationRecord, *, high_confidence_threshold: float = HIGH_CONFIDENCE_THRESHOLD) -> list[str]:
    """All matching category names for one record, sorted for determinism.
    `wrong_tool_selection` / `correct_hypothesis_bad_action` never appear here
    -- see `restricted_category_status()`. Prediction-quality categories are
    gated behind `has_successful_hypothesis()` -- see the Fix 4 module
    docstring."""
    categories = []
    if _retrieval_miss(record):
        categories.append("retrieval_miss")
    if _prediction_unresolved(record):
        categories.append("prediction_unresolved")
    if _wrong_root_cause(record):
        categories.append("wrong_root_cause")
    if _tool_execution_failure(record):
        categories.append("tool_execution_failure")
    if _insufficient_evidence(record):
        categories.append("insufficient_evidence")
    if _unsupported_hypothesis(record):
        categories.append("unsupported_hypothesis")
    if _confidently_wrong(record, high_confidence_threshold):
        categories.append("confidently_wrong")
    if _provider_failure(record):
        categories.append("provider_failure")
    if _evaluation_failure(record):
        categories.append("evaluation_failure")
    if _expected_live_state_limitation(record):
        categories.append("expected_live_state_limitation")
    return sorted(categories)


def restricted_category_status() -> dict[str, str]:
    """Both restricted categories are always `not_assessed`: no objective
    expected-tool or expected-action contract exists in the golden dataset
    (data/synthetic/incidents.json has no such field)."""
    return {category: NOT_ASSESSED for category in RESTRICTED_CATEGORIES}


@dataclass(frozen=True)
class FailureTaxonomyResult:
    counts: dict[str, int]
    by_incident: dict[str, list[str]]
    restricted: dict[str, str]

    def as_dict(self) -> dict:
        return {"counts": self.counts, "by_incident": self.by_incident, "restricted": self.restricted}


def aggregate_failure_taxonomy(
    records: list[IncidentEvaluationRecord], *, high_confidence_threshold: float = HIGH_CONFIDENCE_THRESHOLD
) -> FailureTaxonomyResult:
    counts: dict[str, int] = {category: 0 for category in CATEGORY_RULES}
    by_incident: dict[str, list[str]] = {}
    for record in records:
        categories = classify(record, high_confidence_threshold=high_confidence_threshold)
        by_incident[record.incident_id] = categories
        for category in categories:
            counts[category] += 1
    return FailureTaxonomyResult(counts=counts, by_incident=by_incident, restricted=restricted_category_status())
