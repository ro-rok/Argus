"""M7.4 comparison benchmark: `evaluations.comparison_report`. Builds a real
`EvaluationRunSummary` from the existing offline fixture records
(`evaluations.fixtures`) -- no live provider call anywhere in this file.
"""

from evaluations.causal_adapter import ADAPTER_RULES_VERSION, adapter_rules_sha256
from evaluations.comparison_engine import compute_comparison
from evaluations.comparison_report import render_comparison_report
from evaluations.confidence_diagnostics import (
    confidence_separation,
    confidence_variance,
    modal_confidence_percentage,
    per_component_missing_rate,
    per_component_variance,
    unique_confidence_values,
)
from evaluations.engine import evaluate_records
from evaluations.fixtures import ALL_FIXTURE_RECORDS


def _build_report() -> str:
    result = evaluate_records(
        ALL_FIXTURE_RECORDS, evaluator_version="ARGUS_E2E_CAUSAL_COMPARISON_V1", evaluation_run_id="argus-e2e-causal-comparison-v1-live-run-1",
        dataset_version="test-dataset", corpus_identifier="test-corpus", timestamp="2026-01-01T00:00:00+00:00", run_mode="live_nonbaseline",
    )
    comparison = compute_comparison(result.scored_records)
    diagnostics = {
        "unique_confidence_values": unique_confidence_values(result.scored_records),
        "modal_confidence_percentage": modal_confidence_percentage(result.scored_records),
        "confidence_variance": confidence_variance(result.scored_records),
        "per_component_variance": per_component_variance(result.scored_records),
        "per_component_missing_rate": per_component_missing_rate(result.scored_records),
        "correct_vs_incorrect_separation": confidence_separation(result.scored_records, group_fn=lambda r: r.root_cause_correct),
        "grounded_vs_ungrounded_separation": confidence_separation(result.scored_records, group_fn=lambda r: r.structured_causal_status == "ok" if r.structured_causal_status else None),
    }
    return render_comparison_report(
        run_id="argus-e2e-causal-comparison-v1-live-run-1", evaluator_version="ARGUS_E2E_CAUSAL_COMPARISON_V1",
        baseline_run_id="argus-e2e-baseline-v1-live-run-1", v1_summary=result.summary, comparison_result=comparison,
        confidence_diagnostics=diagnostics, adapter_rules_version=ADAPTER_RULES_VERSION, adapter_rules_hash=adapter_rules_sha256(),
    )


def test_report_is_non_empty_markdown():
    report = _build_report()
    assert report.startswith("#")
    assert len(report) > 500


def test_report_declares_not_a_replacement_baseline():
    report = _build_report()
    assert "NOT a replacement baseline" in report
    assert "NOT an unbiased holdout" in report


def test_report_keeps_v1_and_structured_metrics_in_separate_sections():
    report = _build_report()
    assert "## Historical V1-compatible metrics" in report
    assert "## Structured causal adapter metrics" in report
    v1_section_index = report.index("## Historical V1-compatible metrics")
    structured_section_index = report.index("## Structured causal adapter metrics")
    assert v1_section_index < structured_section_index


def test_report_contains_paired_analysis_table():
    report = _build_report()
    assert "## Paired analysis" in report
    assert "both_correct" in report


def test_report_contains_same_25_limitation_prominently():
    report = _build_report()
    assert "## Same-25 limitation" in report
    assert "NOT an unbiased estimate of generalization" in report


def test_report_explicitly_disclaims_being_a_corrected_or_official_baseline():
    report = _build_report()
    lowered = report.lower()
    assert "not a replacement baseline" in lowered
    assert "not a corrected v1 baseline" in lowered
    assert "not the new official baseline" in lowered


def test_report_includes_confidence_diagnostics_section():
    report = _build_report()
    assert "## Confidence" in report
    assert "Historical modal confidence" in report
    assert "0.55" in report
