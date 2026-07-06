"""M7.2 Phase 6 tests: deterministic failure taxonomy.

One focused test per implemented category rule, the M7.2 correction pass
Fix 4 eligibility gates (prediction-quality categories require a genuinely
produced hypothesis), plus the two restricted categories
(`wrong_tool_selection`, `correct_hypothesis_bad_action`), which must always
report `not_assessed` -- never a fabricated boolean. No live provider or
infrastructure.
"""

from evaluations import failure_taxonomy
from evaluations.normalization import UNRESOLVED
from evaluations.schemas import NOT_ASSESSED, IncidentEvaluationRecord


def _record(**overrides) -> IncidentEvaluationRecord:
    """Default record represents a genuinely-produced, resolved, correct
    hypothesis -- i.e. `has_successful_hypothesis()` is True by default, so
    each test only needs to override what it's actually testing."""
    base = dict(
        evaluator_version="ARGUS_E2E_OFFLINE_FIXTURE_V1",
        evaluation_run_id="run-0001",
        incident_id="INC-001",
        service="checkout-service",
        expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
        predicted_root_cause_label="checkout_promo_code_null_pointer_deploy",
        root_cause_normalization_provenance="deterministic_keyword",
        root_cause_correct=True,
        decision_status="no_action_reported",
        evidence_sufficient=True,
        evidence_rounds=1,
        tool_success_count=1,
        tool_failure_count=0,
        supported_evidence_count=1,
        retrieval_hit_at_2=True,
        raw_hypothesis_text="a plausible root-cause hypothesis",
        evaluation_errors=[],
    )
    base.update(overrides)
    return IncidentEvaluationRecord(**base)


def _fatal_record_with_no_hypothesis(**overrides) -> IncidentEvaluationRecord:
    """A record representing a fatal evaluation/provider failure that
    prevented a hypothesis from ever being produced -- the exact shape the
    M7.2 correction pass Fix 4 defect was found on."""
    base = dict(
        root_cause_correct=None,
        predicted_root_cause_label=UNRESOLVED,
        root_cause_normalization_provenance=UNRESOLVED,
        raw_hypothesis_text=None,
        deterministic_confidence=None,
        evidence_sufficient=None,
        retrieval_hit_at_2=None,
        supported_evidence_count=0,
        evaluation_errors=["groq_provider_error: rate_limited"],
    )
    base.update(overrides)
    return _record(**base)


# ---------------------------------------------------------------------------
# has_successful_hypothesis()
# ---------------------------------------------------------------------------


def test_has_successful_hypothesis_true_for_a_genuine_prediction():
    assert failure_taxonomy.has_successful_hypothesis(_record()) is True


def test_has_successful_hypothesis_false_when_evaluation_errors_present():
    assert failure_taxonomy.has_successful_hypothesis(_record(evaluation_errors=["x"])) is False


def test_has_successful_hypothesis_false_when_no_raw_hypothesis_text():
    assert failure_taxonomy.has_successful_hypothesis(_record(raw_hypothesis_text=None)) is False


def test_has_successful_hypothesis_false_when_root_cause_correct_is_none():
    assert failure_taxonomy.has_successful_hypothesis(_record(root_cause_correct=None)) is False


# ---------------------------------------------------------------------------
# Category rules (positive/negative)
# ---------------------------------------------------------------------------


def test_retrieval_miss_rule():
    assert "retrieval_miss" in failure_taxonomy.classify(_record(retrieval_hit_at_2=False))
    assert "retrieval_miss" not in failure_taxonomy.classify(_record(retrieval_hit_at_2=True))
    assert "retrieval_miss" not in failure_taxonomy.classify(_record(retrieval_hit_at_2=None))


def test_prediction_unresolved_rule():
    record = _record(predicted_root_cause_label=UNRESOLVED, root_cause_normalization_provenance=UNRESOLVED, root_cause_correct=False)
    assert "prediction_unresolved" in failure_taxonomy.classify(record)
    assert "prediction_unresolved" not in failure_taxonomy.classify(_record())


def test_wrong_root_cause_rule():
    assert "wrong_root_cause" in failure_taxonomy.classify(_record(root_cause_correct=False, predicted_root_cause_label="x"))
    assert "wrong_root_cause" not in failure_taxonomy.classify(_record(root_cause_correct=True))


def test_tool_execution_failure_rule():
    assert "tool_execution_failure" in failure_taxonomy.classify(_record(tool_success_count=0, tool_failure_count=1))
    assert "tool_execution_failure" not in failure_taxonomy.classify(_record(tool_success_count=1, tool_failure_count=0))


def test_tool_execution_failure_rule_requires_execution_to_have_been_attempted():
    """tool_failure_count > 0 already implies execution was attempted, but the
    rule is written as an explicit two-part gate (Fix 4) -- confirm a record
    with zero attempted calls never fires regardless."""
    record = _record(tool_success_count=0, tool_failure_count=0)
    assert "tool_execution_failure" not in failure_taxonomy.classify(record)


def test_insufficient_evidence_rule():
    assert "insufficient_evidence" in failure_taxonomy.classify(_record(evidence_sufficient=False))
    assert "insufficient_evidence" not in failure_taxonomy.classify(_record(evidence_sufficient=True))
    assert "insufficient_evidence" not in failure_taxonomy.classify(_record(evidence_sufficient=None))


def test_unsupported_hypothesis_rule():
    assert "unsupported_hypothesis" in failure_taxonomy.classify(_record(supported_evidence_count=0))
    assert "unsupported_hypothesis" not in failure_taxonomy.classify(_record(supported_evidence_count=1))


def test_confidently_wrong_rule_requires_both_high_confidence_and_wrong():
    wrong_high_conf = _record(deterministic_confidence=0.9, root_cause_correct=False, predicted_root_cause_label="x")
    assert "confidently_wrong" in failure_taxonomy.classify(wrong_high_conf, high_confidence_threshold=0.8)

    wrong_low_conf = _record(deterministic_confidence=0.3, root_cause_correct=False, predicted_root_cause_label="x")
    assert "confidently_wrong" not in failure_taxonomy.classify(wrong_low_conf, high_confidence_threshold=0.8)

    correct_high_conf = _record(deterministic_confidence=0.9, root_cause_correct=True)
    assert "confidently_wrong" not in failure_taxonomy.classify(correct_high_conf, high_confidence_threshold=0.8)

    no_confidence = _record(deterministic_confidence=None, root_cause_correct=False, predicted_root_cause_label="x")
    assert "confidently_wrong" not in failure_taxonomy.classify(no_confidence)


def test_provider_failure_rule_matches_known_keywords():
    assert "provider_failure" in failure_taxonomy.classify(_record(evaluation_errors=["groq_provider_error: rate_limited"]))
    assert "provider_failure" in failure_taxonomy.classify(_record(evaluation_errors=["OPENAI_TIMEOUT"]))
    assert "provider_failure" not in failure_taxonomy.classify(_record(evaluation_errors=["schema_validation_failed"]))
    assert "provider_failure" not in failure_taxonomy.classify(_record(evaluation_errors=[]))


def test_evaluation_failure_rule_fires_on_any_error():
    assert "evaluation_failure" in failure_taxonomy.classify(_record(evaluation_errors=["schema_validation_failed"]))
    assert "evaluation_failure" not in failure_taxonomy.classify(_record(evaluation_errors=[]))


def test_expected_live_state_limitation_rule():
    """Objective proxy: hit the accepted 3-round evidence cap while still
    insufficient (app.agent.investigation.routing evidence_rounds >= 3 branch)."""
    capped_and_insufficient = _record(evidence_rounds=3, evidence_sufficient=False)
    assert "expected_live_state_limitation" in failure_taxonomy.classify(capped_and_insufficient)

    capped_but_sufficient = _record(evidence_rounds=3, evidence_sufficient=True)
    assert "expected_live_state_limitation" not in failure_taxonomy.classify(capped_but_sufficient)

    not_capped = _record(evidence_rounds=1, evidence_sufficient=False)
    assert "expected_live_state_limitation" not in failure_taxonomy.classify(not_capped)


def test_multiple_categories_can_apply_simultaneously():
    record = _record(
        retrieval_hit_at_2=False,
        root_cause_correct=False,
        predicted_root_cause_label="x",
        tool_success_count=0,
        tool_failure_count=2,
        evidence_sufficient=False,
    )
    categories = failure_taxonomy.classify(record)
    assert "retrieval_miss" in categories
    assert "wrong_root_cause" in categories
    assert "tool_execution_failure" in categories
    assert "insufficient_evidence" in categories


# ---------------------------------------------------------------------------
# Fix 4: fatal records must never receive prediction-quality categories
# ---------------------------------------------------------------------------


def test_fatal_provider_failure_with_no_hypothesis_receives_only_execution_categories():
    record = _fatal_record_with_no_hypothesis()
    categories = failure_taxonomy.classify(record)
    assert categories == ["evaluation_failure", "provider_failure"]


def test_fatal_evaluation_failure_with_no_hypothesis_is_not_prediction_unresolved():
    """The exact defect this fix corrects: root_cause_normalization_provenance
    == 'unresolved' on a fatal record must NOT earn prediction_unresolved --
    no prediction was ever attempted, so there is nothing to judge as
    unresolved."""
    record = _fatal_record_with_no_hypothesis()
    assert record.root_cause_normalization_provenance == UNRESOLVED  # sentinel-only, not a real judgment
    assert "prediction_unresolved" not in failure_taxonomy.classify(record)


def test_fatal_evaluation_failure_with_no_hypothesis_is_not_unsupported_hypothesis():
    record = _fatal_record_with_no_hypothesis(supported_evidence_count=0)
    assert "unsupported_hypothesis" not in failure_taxonomy.classify(record)


def test_fatal_evaluation_failure_with_no_hypothesis_is_not_wrong_root_cause():
    record = _fatal_record_with_no_hypothesis()
    assert "wrong_root_cause" not in failure_taxonomy.classify(record)


def test_fatal_evaluation_failure_with_no_hypothesis_is_not_confidently_wrong():
    record = _fatal_record_with_no_hypothesis(deterministic_confidence=0.95)
    assert "confidently_wrong" not in failure_taxonomy.classify(record)


def test_scored_unresolved_prediction_still_receives_prediction_unresolved():
    """The gate must not over-correct: a genuinely-produced hypothesis that
    failed to normalize must still be tagged prediction_unresolved."""
    record = _record(
        predicted_root_cause_label=UNRESOLVED,
        root_cause_normalization_provenance=UNRESOLVED,
        root_cause_correct=False,
        raw_hypothesis_text="a vague, unresolvable hypothesis",
        evaluation_errors=[],
    )
    assert "prediction_unresolved" in failure_taxonomy.classify(record)


def test_scored_wrong_prediction_still_receives_wrong_root_cause():
    record = _record(root_cause_correct=False, predicted_root_cause_label="some_other_label")
    assert "wrong_root_cause" in failure_taxonomy.classify(record)


def test_high_confidence_scored_wrong_prediction_still_receives_confidently_wrong():
    record = _record(root_cause_correct=False, predicted_root_cause_label="some_other_label", deterministic_confidence=0.95)
    assert "confidently_wrong" in failure_taxonomy.classify(record, high_confidence_threshold=0.8)


# ---------------------------------------------------------------------------
# Restricted categories
# ---------------------------------------------------------------------------


def test_restricted_categories_are_always_not_assessed():
    status = failure_taxonomy.restricted_category_status()
    assert status["wrong_tool_selection"] == NOT_ASSESSED
    assert status["correct_hypothesis_bad_action"] == NOT_ASSESSED


def test_restricted_categories_never_appear_in_classify_output():
    record = _record(root_cause_correct=False, predicted_root_cause_label="x", tool_failure_count=1)
    categories = failure_taxonomy.classify(record)
    assert "wrong_tool_selection" not in categories
    assert "correct_hypothesis_bad_action" not in categories


def test_restricted_categories_remain_not_assessed_even_for_fatal_records():
    status = failure_taxonomy.restricted_category_status()
    assert status["wrong_tool_selection"] == NOT_ASSESSED
    assert status["correct_hypothesis_bad_action"] == NOT_ASSESSED


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------


def test_aggregate_failure_taxonomy_counts_and_by_incident():
    records = [
        _record(incident_id="INC-001", root_cause_correct=True),
        _record(incident_id="INC-002", root_cause_correct=False, predicted_root_cause_label="x", retrieval_hit_at_2=False),
    ]
    result = failure_taxonomy.aggregate_failure_taxonomy(records)
    assert result.counts["wrong_root_cause"] == 1
    assert result.counts["retrieval_miss"] == 1
    assert result.by_incident["INC-001"] == []
    assert "wrong_root_cause" in result.by_incident["INC-002"]
    assert result.restricted["wrong_tool_selection"] == NOT_ASSESSED


def test_aggregate_failure_taxonomy_deterministic_and_excludes_fatal_records_from_prediction_quality_counts():
    records = [
        _record(incident_id="INC-001", root_cause_correct=True),
        _fatal_record_with_no_hypothesis(incident_id="INC-002"),
    ]
    result_a = failure_taxonomy.aggregate_failure_taxonomy(records)
    result_b = failure_taxonomy.aggregate_failure_taxonomy(records)
    assert result_a.counts == result_b.counts
    assert result_a.counts["prediction_unresolved"] == 0
    assert result_a.counts["unsupported_hypothesis"] == 0
    assert result_a.counts["evaluation_failure"] == 1
    assert result_a.counts["provider_failure"] == 1


def test_aggregate_failure_taxonomy_empty_input():
    result = failure_taxonomy.aggregate_failure_taxonomy([])
    assert all(count == 0 for count in result.counts.values())
    assert result.by_incident == {}
