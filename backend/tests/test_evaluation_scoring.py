"""M7.2 Phase 1 tests: deterministic prediction scoring.

Proves `evaluations.scoring.score_hypothesis` is a thin, faithful wrapper
around the frozen M7.1 normalizers -- it reshapes their output into
record-ready fields without changing precedence, ambiguity behavior, or rule
content. No live provider or infrastructure.
"""

from evaluations.normalization import (
    DETERMINISTIC_KEYWORD,
    STRUCTURED,
    UNRESOLVED,
    load_category_rules,
    load_root_cause_rules,
)
from evaluations.scoring import score_hypothesis

ROOT_CAUSE_RULES = load_root_cause_rules()
CATEGORY_RULES = load_category_rules()


def test_correct_complete_phrase_scores_correct_with_candidates():
    score = score_hypothesis(
        "the v2.14.0 deploy introduced a null-pointer bug when handling a promo_code",
        expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
        expected_category_label="checkout_deploy_regression",
        root_cause_rules=ROOT_CAUSE_RULES,
        category_rules=CATEGORY_RULES,
    )
    assert score.predicted_root_cause_label == "checkout_promo_code_null_pointer_deploy"
    assert score.root_cause_normalization_provenance == DETERMINISTIC_KEYWORD
    assert score.root_cause_normalization_candidates == ["checkout_promo_code_null_pointer_deploy"]
    assert score.root_cause_correct is True
    assert score.root_cause_ambiguous is False


def test_wrong_label_scores_incorrect_but_resolved():
    score = score_hypothesis(
        "the v2.14.0 deploy introduced a null-pointer bug when handling a promo_code",
        expected_root_cause_label="payment_payflow_partial_gateway_outage",
        root_cause_rules=ROOT_CAUSE_RULES,
    )
    assert score.predicted_root_cause_label == "checkout_promo_code_null_pointer_deploy"
    assert score.root_cause_correct is False
    assert score.root_cause_normalization_provenance != UNRESOLVED


def test_zero_match_scores_unresolved_and_incorrect():
    score = score_hypothesis(
        "completely unrelated weather report text",
        expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
        root_cause_rules=ROOT_CAUSE_RULES,
    )
    assert score.predicted_root_cause_label == UNRESOLVED
    assert score.root_cause_normalization_provenance == UNRESOLVED
    assert score.root_cause_correct is False
    assert score.root_cause_ambiguous is False  # zero-match, not ambiguous multi-match


def test_ambiguous_multi_match_flags_ambiguous_diagnostic():
    labels = list(ROOT_CAUSE_RULES["labels"].items())
    label_a, rule_a = labels[0]
    label_b, rule_b = labels[1]
    text_a = " and ".join(group[0] for group in rule_a["required_groups"])
    text_b = " and ".join(group[0] for group in rule_b["required_groups"])
    score = score_hypothesis(
        f"{text_a} and separately {text_b}",
        expected_root_cause_label=label_a,
        root_cause_rules=ROOT_CAUSE_RULES,
    )
    assert score.predicted_root_cause_label == UNRESOLVED
    assert score.root_cause_ambiguous is True
    assert label_a in score.root_cause_normalization_candidates
    assert label_b in score.root_cause_normalization_candidates
    assert score.root_cause_correct is False


def test_structured_cause_id_short_circuits_and_scores_correct():
    score = score_hypothesis(
        "irrelevant text",
        expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
        structured_cause_id="checkout_promo_code_null_pointer_deploy",
        root_cause_rules=ROOT_CAUSE_RULES,
    )
    assert score.predicted_root_cause_label == "checkout_promo_code_null_pointer_deploy"
    assert score.root_cause_normalization_provenance == STRUCTURED
    assert score.root_cause_correct is True


def test_category_scoring_only_runs_when_expected_category_label_supplied():
    without_category = score_hypothesis(
        "the v2.14.0 deploy introduced a null-pointer bug when handling a promo_code",
        expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
        root_cause_rules=ROOT_CAUSE_RULES,
    )
    assert without_category.predicted_category_label is None
    assert without_category.category_normalization_provenance is None
    assert without_category.category_correct is None
    assert without_category.category_normalization_candidates == []

    with_category = score_hypothesis(
        "checkout-service's v2.14.0 deploy introduced a null-pointer bug involving promo_code",
        expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
        expected_category_label="checkout_deploy_regression",
        root_cause_rules=ROOT_CAUSE_RULES,
        category_rules=CATEGORY_RULES,
    )
    assert with_category.predicted_category_label == "checkout_deploy_regression"
    assert with_category.category_correct is True


def test_category_can_be_correct_while_root_cause_is_wrong():
    """A category-plausible but exact-wrong guess -- proves the two scoring
    paths are genuinely independent, per ARGUS_E2E_EVALUATION_V1.md Fix 1."""
    score = score_hypothesis(
        "checkout-service deploy regression",
        expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
        expected_category_label="checkout_deploy_regression",
        root_cause_rules=ROOT_CAUSE_RULES,
        category_rules=CATEGORY_RULES,
    )
    assert score.root_cause_correct is False
    assert score.root_cause_normalization_provenance == UNRESOLVED
    assert score.category_correct is True


def test_score_hypothesis_does_not_mutate_rules_dicts():
    """No benchmark rule mutation in code -- calling the scorer repeatedly must
    never alter the loaded rules dict."""
    import copy

    before = copy.deepcopy(ROOT_CAUSE_RULES)
    score_hypothesis(
        "the v2.14.0 deploy introduced a null-pointer bug when handling a promo_code",
        expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
        root_cause_rules=ROOT_CAUSE_RULES,
    )
    assert ROOT_CAUSE_RULES == before
