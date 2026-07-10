"""M9.7 Phase F: offline structural tests for the frozen semantic-grounding
case set and runner -- no live judge call anywhere in this file (judge_
enabled=False throughout). Proves the case set is well-formed and that the
runner's V2/V3 wiring produces a full result for every case regardless of
judge availability."""

from app.agent.investigation.semantic_grounding import V3_SEMANTIC_PRIMARY_FIELDS
from evaluations.semantic_grounding.cases import FROZEN_CASES
from evaluations.semantic_grounding.runner import compute_summary, run_case


def test_case_ids_are_unique():
    ids = [c.case_id for c in FROZEN_CASES]
    assert len(ids) == len(set(ids))


def test_every_case_targets_a_valid_v3_primary_field():
    for case in FROZEN_CASES:
        assert case.assertion_field in V3_SEMANTIC_PRIMARY_FIELDS, case.case_id


def test_every_case_has_at_least_one_supports_or_contradicts_reference():
    for case in FROZEN_CASES:
        assert case.supports_evidence_ids or case.contradicts_evidence_ids, case.case_id


def test_required_negative_cases_present_for_real_inc_001_and_005():
    negatives = {c.case_id: c for c in FROZEN_CASES if c.category == "required_negative"}
    assert "SG-001" in negatives and negatives["SG-001"].incident_id == "REAL-INC-001"
    assert "SG-002" in negatives and negatives["SG-002"].incident_id == "REAL-INC-005"
    assert negatives["SG-001"].expected_semantic_support_status == "unsupported"
    assert negatives["SG-002"].expected_semantic_support_status == "unsupported"


def test_case_set_includes_both_positive_and_negative_expected_labels():
    labels = {c.expected_semantic_support_status for c in FROZEN_CASES}
    assert "supported" in labels
    assert "unsupported" in labels
    assert len(labels) >= 3


def test_every_case_source_is_honestly_labeled():
    for case in FROZEN_CASES:
        assert case.source in ("real_artifact", "constructed_from_real_evidence", "constructed_synthetic"), case.case_id
        assert case.derivation_note.strip(), case.case_id


def test_run_case_produces_a_full_result_without_judge_for_every_case():
    """judge_enabled=False -- proves the runner never crashes on any frozen
    case regardless of live-provider availability, and every case that
    resolves fully deterministically (no judge needed) still gets a
    definitive result."""
    results = [run_case(case, judge_enabled=False) for case in FROZEN_CASES]
    assert len(results) == len(FROZEN_CASES)
    for result in results:
        assert result.v2_result in ("grounded", "structurally_invalid")
        assert result.v3_result in ("supported", "unsupported", "contradicted", "insufficient_evidence", "not_assessable")


def test_deterministically_resolved_cases_match_expected_without_a_judge():
    """SG-007 (failed tool) and SG-009 (query rejected) never need the
    judge -- they must match their expected label even with judge_enabled=
    False, proving the deterministic guard layer alone is sufficient for
    these shapes."""
    for case_id in ("SG-007", "SG-009"):
        case = next(c for c in FROZEN_CASES if c.case_id == case_id)
        result = run_case(case, judge_enabled=False)
        assert result.v3_result == case.expected_semantic_support_status, case_id
        assert not result.semantic_judge_called


def test_compute_summary_handles_all_not_assessable_without_dividing_by_zero():
    results = [run_case(case, judge_enabled=False) for case in FROZEN_CASES]
    summary = compute_summary(results)
    assert 0.0 <= summary.overall_accuracy <= 1.0
    assert 0.0 <= summary.false_support_rate <= 1.0
    assert 0.0 <= summary.false_rejection_rate <= 1.0
