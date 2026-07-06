"""M7.2 Phase 6 tests: deterministic failure taxonomy.

One focused test per implemented category rule, plus the two restricted
categories (`wrong_tool_selection`, `correct_hypothesis_bad_action`), which
must always report `not_assessed` -- never a fabricated boolean. No live
provider or infrastructure.
"""

from evaluations import failure_taxonomy
from evaluations.normalization import UNRESOLVED
from evaluations.schemas import NOT_ASSESSED, IncidentEvaluationRecord


def _record(**overrides) -> IncidentEvaluationRecord:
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
        tool_failure_count=0,
        supported_evidence_count=1,
        retrieval_hit_at_2=True,
    )
    base.update(overrides)
    return IncidentEvaluationRecord(**base)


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
    assert "tool_execution_failure" in failure_taxonomy.classify(_record(tool_failure_count=1))
    assert "tool_execution_failure" not in failure_taxonomy.classify(_record(tool_failure_count=0))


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
        tool_failure_count=2,
        evidence_sufficient=False,
    )
    categories = failure_taxonomy.classify(record)
    assert "retrieval_miss" in categories
    assert "wrong_root_cause" in categories
    assert "tool_execution_failure" in categories
    assert "insufficient_evidence" in categories


def test_restricted_categories_are_always_not_assessed():
    status = failure_taxonomy.restricted_category_status()
    assert status["wrong_tool_selection"] == NOT_ASSESSED
    assert status["correct_hypothesis_bad_action"] == NOT_ASSESSED


def test_restricted_categories_never_appear_in_classify_output():
    record = _record(root_cause_correct=False, predicted_root_cause_label="x", tool_failure_count=1)
    categories = failure_taxonomy.classify(record)
    assert "wrong_tool_selection" not in categories
    assert "correct_hypothesis_bad_action" not in categories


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


def test_aggregate_failure_taxonomy_empty_input():
    result = failure_taxonomy.aggregate_failure_taxonomy([])
    assert all(count == 0 for count in result.counts.values())
    assert result.by_incident == {}
