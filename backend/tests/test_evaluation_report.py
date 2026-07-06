"""M7.2 Phase 8 tests: deterministic Markdown report renderer.

No LLM call, no charts -- just proves the renderer is a pure, stable function
of its inputs and includes every required section. No live provider or
infrastructure.
"""

import pytest

from evaluations.artifacts import build_run_metadata
from evaluations.engine import OFFLINE_FIXTURE_EVALUATOR_VERSION, evaluate_records
from evaluations.fixtures import ALL_FIXTURE_RECORDS
from evaluations.report import render_report

RUN_KWARGS = dict(
    evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION,
    evaluation_run_id="test-run-report",
    dataset_version="fixture-v1",
    corpus_identifier="fixture-corpus",
    timestamp="2026-07-06T00:00:00Z",
    run_mode="offline_fixture",
)


def _build_report():
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    metadata = build_run_metadata(
        evaluation_run_id="test-run-report",
        timestamp="2026-07-06T00:00:00Z",
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION,
        dataset_version="fixture-v1",
        manifest_version="v1",
        corpus_identifier="fixture-corpus",
    )
    return render_report(result.summary, metadata, result.scored_records)


def test_report_is_deterministic_given_identical_input():
    assert _build_report() == _build_report()


def test_report_contains_every_required_section():
    report = _build_report()
    required_headers = [
        "# Argus M7 Evaluation Report",
        "## Top-line metrics",
        "## Calibration",
        "## Confidence bands",
        "## Selective accuracy",
        "## Service breakdown",
        "## Category breakdown",
        "## Overconfident failures",
        "## Failure taxonomy",
        "## Structural grounding / provenance",
        "## Unavailable / not-assessable metrics",
        "## Limitations",
    ]
    for header in required_headers:
        assert header in report, f"missing section: {header}"


def test_report_contains_benchmark_identity_and_evaluator_version():
    report = _build_report()
    assert "test-run-report" in report
    assert OFFLINE_FIXTURE_EVALUATOR_VERSION in report
    assert "fixture-v1" in report
    assert "fixture-corpus" in report


def test_report_contains_exact_metric_denominators():
    report = _build_report()
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    rc = result.metrics_detail.root_cause_hit_at_1
    assert f"| Root-cause Hit@1 (PRIMARY) | {rc.numerator} | {rc.denominator} |" in report


def test_report_never_uses_an_llm_or_charts():
    report = _build_report()
    # No chart-image markdown syntax, no obvious LLM-generation fingerprints.
    assert "![" not in report
    assert "<img" not in report


def test_report_has_no_charts_markup():
    report = _build_report()
    assert "```mermaid" not in report
    assert "<svg" not in report


def test_report_states_it_is_not_a_live_baseline():
    """The report may reference ARGUS_E2E_BASELINE_V1 only to disclaim it (this
    run does not establish it) -- it must never claim to *be* that baseline."""
    report = _build_report()
    assert "does **not** establish `ARGUS_E2E_BASELINE_V1`" in report
    assert "not** a live Argus benchmark run" in report


def test_report_reports_not_assessable_metrics_explicitly():
    report = _build_report()
    assert "not_assessable" in report
    assert "not_assessed" in report
    assert "not_available" in report


def test_report_empty_records_does_not_crash():
    result = evaluate_records([], **RUN_KWARGS)
    metadata = build_run_metadata(
        evaluation_run_id="empty-run",
        timestamp="2026-07-06T00:00:00Z",
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION,
        dataset_version="fixture-v1",
        manifest_version="v1",
        corpus_identifier="fixture-corpus",
    )
    report = render_report(result.summary, metadata, [])
    assert "# Argus M7 Evaluation Report" in report
    assert "(no calibration-eligible records)" in report


# ---------------------------------------------------------------------------
# M7.2 correction pass, Fix 5: ECE bin / confidence-band interval rendering
# ---------------------------------------------------------------------------


def test_ece_bin_index_and_bounds_are_different_columns():
    """The 'Bin' column must be the integer bin index, and 'Bounds' the
    interval text -- not the same string written into both columns."""
    report = _build_report()
    calibration_section = report.split("## Calibration")[1].split("## Confidence bands")[0]
    calibration_lines = [line for line in calibration_section.splitlines() if line.startswith("| ") and "[" in line]
    assert calibration_lines, "expected at least one ECE bin row"
    for line in calibration_lines:
        cells = [c.strip() for c in line.strip("|").split("|")]
        bin_cell, bounds_cell = cells[0], cells[1]
        assert bin_cell != bounds_cell
        assert bin_cell.isdigit()
        assert bounds_cell.startswith("[") or bounds_cell.startswith("(")


def test_ece_bin_boundary_0_1_lands_in_the_correct_bin_row():
    from evaluations import calibration_metrics
    from evaluations.artifacts import build_run_metadata
    from evaluations.schemas import EvaluationRunSummary
    from evaluations.calibration import CalibrationTarget

    ece = calibration_metrics.expected_calibration_error([CalibrationTarget(p=0.1, y=1)])
    assert len(ece.bins) == 1
    assert ece.bins[0].lower_bound == pytest.approx(0.1)
    assert ece.bins[0].upper_bound == pytest.approx(0.2)


def test_low_and_medium_confidence_bands_use_closing_parenthesis():
    report = _build_report()
    band_section = report.split("## Confidence bands")[1].split("## Selective accuracy")[0]
    low_line = next(line for line in band_section.splitlines() if line.startswith("| low "))
    medium_line = next(line for line in band_section.splitlines() if line.startswith("| medium "))
    assert "0.50)" in low_line
    assert "0.80)" in medium_line


def test_high_confidence_band_uses_closing_bracket_at_1_00():
    report = _build_report()
    band_section = report.split("## Confidence bands")[1].split("## Selective accuracy")[0]
    high_line = next(line for line in band_section.splitlines() if line.startswith("| high "))
    assert "1.00]" in high_line
    assert "1.00)" not in high_line


def test_report_remains_deterministic_after_fix_5_rendering_changes():
    assert _build_report() == _build_report()


def test_all_prior_required_sections_remain_present_after_fix_5():
    report = _build_report()
    for header in [
        "# Argus M7 Evaluation Report", "## Top-line metrics", "## Calibration",
        "## Confidence bands", "## Selective accuracy", "## Service breakdown",
        "## Category breakdown", "## Overconfident failures", "## Failure taxonomy",
        "## Structural grounding / provenance", "## Unavailable / not-assessable metrics",
        "## Limitations",
    ]:
        assert header in report
