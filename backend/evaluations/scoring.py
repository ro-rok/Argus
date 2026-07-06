"""M7.2 Phase 1: deterministic prediction scoring.

Wraps the frozen M7.1 normalization contracts (`evaluations.normalization`) to
turn a single raw hypothesis prediction into the exact fields
`IncidentEvaluationRecord` (M7.1, `evaluations.schemas`) expects: predicted
label, provenance, matched-rule candidates, an ambiguity diagnostic, and the
correctness bit against the frozen expected label.

This module does not change normalization precedence, ambiguity behavior, or
rule content in any way -- it only calls `normalize_root_cause_prediction()`
and `normalize_category_prediction()` exactly as frozen and reshapes their
output. It has no dependency on `app.*` and is never imported by production
code (see `test_production_app_package_never_imports_the_evaluations_package`).
"""

from dataclasses import dataclass

from evaluations.normalization import (
    UNRESOLVED,
    NormalizationResult,
    load_category_rules,
    load_root_cause_rules,
    normalize_category_prediction,
    normalize_root_cause_prediction,
)


@dataclass(frozen=True)
class HypothesisScore:
    """The normalization-derived fields for a single incident's prediction."""

    predicted_root_cause_label: str
    root_cause_normalization_provenance: str
    root_cause_normalization_candidates: list[str]
    root_cause_ambiguous: bool
    root_cause_correct: bool

    predicted_category_label: str | None
    category_normalization_provenance: str | None
    category_normalization_candidates: list[str]
    category_ambiguous: bool
    category_correct: bool | None


def _ambiguous(result: NormalizationResult) -> bool:
    """An ambiguity diagnostic distinct from a true zero-match: more than one
    rule matched simultaneously, which is why the result fell back to
    `unresolved` (see `evaluations.normalization`'s fail-closed behavior)."""
    return result.provenance == UNRESOLVED and len(result.candidate_labels) > 1


def score_hypothesis(
    raw_hypothesis_text: str,
    *,
    expected_root_cause_label: str,
    expected_category_label: str | None = None,
    structured_cause_id: str | None = None,
    root_cause_rules: dict | None = None,
    category_rules: dict | None = None,
) -> HypothesisScore:
    """Score one raw hypothesis against one incident's frozen expected labels.

    Root-cause scoring always runs. Category scoring only runs when the caller
    supplies `expected_category_label` -- the category label is a SECONDARY
    metric (see ARGUS_E2E_EVALUATION_V1.md Fix 1) and some callers (e.g. a
    fixture exercising only root-cause behavior) may not have it available.
    """
    root_cause_rules = root_cause_rules if root_cause_rules is not None else load_root_cause_rules()
    root_cause_result = normalize_root_cause_prediction(
        raw_hypothesis_text, structured_cause_id=structured_cause_id, rules=root_cause_rules
    )

    category_result: NormalizationResult | None = None
    if expected_category_label is not None:
        category_rules = category_rules if category_rules is not None else load_category_rules()
        category_result = normalize_category_prediction(raw_hypothesis_text, rules=category_rules)

    return HypothesisScore(
        predicted_root_cause_label=root_cause_result.predicted_label,
        root_cause_normalization_provenance=root_cause_result.provenance,
        root_cause_normalization_candidates=list(root_cause_result.candidate_labels),
        root_cause_ambiguous=_ambiguous(root_cause_result),
        root_cause_correct=root_cause_result.predicted_label == expected_root_cause_label,
        predicted_category_label=category_result.predicted_label if category_result else None,
        category_normalization_provenance=category_result.provenance if category_result else None,
        category_normalization_candidates=list(category_result.candidate_labels) if category_result else [],
        category_ambiguous=_ambiguous(category_result) if category_result else False,
        category_correct=(category_result.predicted_label == expected_category_label) if category_result else None,
    )
