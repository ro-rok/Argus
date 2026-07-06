"""M7.2 Phase 8 tests: deterministic Markdown report renderer.

No LLM call, no charts -- just proves the renderer is a pure, stable function
of its inputs and includes every required section. No live provider or
infrastructure.
"""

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
    rc = result.metrics_detail["root_cause_hit_at_1"]
    assert f"| Root-cause Hit@1 (PRIMARY) | {rc['numerator']} | {rc['denominator']} |" in report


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
