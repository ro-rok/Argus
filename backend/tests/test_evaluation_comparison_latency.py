"""M7.4 final correctness closure, Item 5: latency disclosure. No live
provider call anywhere in this file -- latency/evidence-round values are
read from the two already-frozen record sets via the project's existing
`evaluations.metrics` functions, never re-measured.
"""

from pathlib import Path

import pytest

from evaluations.comparison_errata import compute_latency_comparison, render_latency_section
from evaluations.metrics import evidence_round_stats, latency_percentiles
from evaluations.schemas import IncidentEvaluationRecord

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE_RECORDS_PATH = REPO_ROOT / "backend" / "evaluations" / "runs" / "argus-e2e-baseline-v1-live-run-1" / "records.json"
COMPARISON_RECORDS_PATH = REPO_ROOT / "backend" / "evaluations" / "comparisons" / "argus-e2e-causal-comparison-v1-live-run-1" / "records.json"


def _load(path: Path) -> list[IncidentEvaluationRecord]:
    import json

    return [IncidentEvaluationRecord(**r) for r in json.loads(path.read_text(encoding="utf-8"))]


def test_compute_latency_comparison_ratios():
    latency = compute_latency_comparison(
        baseline_p50_ms=31698.6, baseline_p95_ms=62878.9, comparison_p50_ms=99728.7, comparison_p95_ms=189594.7,
        baseline_average_evidence_rounds=1.125, comparison_average_evidence_rounds=2.0833333333333335,
    )
    assert latency.p50_ratio == pytest.approx(3.1466, abs=0.001)
    assert latency.p95_ratio == pytest.approx(3.0153, abs=0.001)


def test_render_latency_section_states_regression_without_single_factor_causation():
    latency = compute_latency_comparison(
        baseline_p50_ms=31698.6, baseline_p95_ms=62878.9, comparison_p50_ms=99728.7, comparison_p95_ms=189594.7,
        baseline_average_evidence_rounds=1.125, comparison_average_evidence_rounds=2.0833333333333335,
    )
    lines = render_latency_section(latency)
    text = "\n".join(lines)
    assert "threefold" in text
    assert "does not establish that structured causal generation alone caused" in text
    assert "evidence rounds also increased materially" in text
    assert "decomposed separately" in text
    assert "M8 or a later dedicated performance milestone" in text


def test_render_latency_section_includes_evidence_round_values():
    latency = compute_latency_comparison(
        baseline_p50_ms=31698.6, baseline_p95_ms=62878.9, comparison_p50_ms=99728.7, comparison_p95_ms=189594.7,
        baseline_average_evidence_rounds=1.125, comparison_average_evidence_rounds=2.0833333333333335,
    )
    text = "\n".join(render_latency_section(latency))
    assert "1.12" in text or "1.13" in text
    assert "2.08" in text


@pytest.mark.skipif(not (BASELINE_RECORDS_PATH.is_file() and COMPARISON_RECORDS_PATH.is_file()), reason="frozen record sets not present in this checkout")
def test_historical_and_comparison_latency_values_read_from_artifacts():
    baseline = _load(BASELINE_RECORDS_PATH)
    comparison = _load(COMPARISON_RECORDS_PATH)

    baseline_lat = latency_percentiles(baseline)
    comparison_lat = latency_percentiles(comparison)

    assert baseline_lat.p50_ms == pytest.approx(31698.6, abs=1.0)
    assert baseline_lat.p95_ms == pytest.approx(62878.9, abs=1.0)
    assert comparison_lat.p50_ms == pytest.approx(99728.7, abs=1.0)
    assert comparison_lat.p95_ms == pytest.approx(189594.7, abs=1.0)


@pytest.mark.skipif(not (BASELINE_RECORDS_PATH.is_file() and COMPARISON_RECORDS_PATH.is_file()), reason="frozen record sets not present in this checkout")
def test_p50_and_p95_ratios_calculated_correctly_from_real_artifacts():
    baseline = _load(BASELINE_RECORDS_PATH)
    comparison = _load(COMPARISON_RECORDS_PATH)

    baseline_lat = latency_percentiles(baseline)
    comparison_lat = latency_percentiles(comparison)
    latency = compute_latency_comparison(
        baseline_p50_ms=baseline_lat.p50_ms, baseline_p95_ms=baseline_lat.p95_ms,
        comparison_p50_ms=comparison_lat.p50_ms, comparison_p95_ms=comparison_lat.p95_ms,
        baseline_average_evidence_rounds=evidence_round_stats(baseline).average,
        comparison_average_evidence_rounds=evidence_round_stats(comparison).average,
    )
    assert latency.p50_ratio == pytest.approx(3.15, abs=0.02)
    assert latency.p95_ratio == pytest.approx(3.02, abs=0.02)


@pytest.mark.skipif(not (BASELINE_RECORDS_PATH.is_file() and COMPARISON_RECORDS_PATH.is_file()), reason="frozen record sets not present in this checkout")
def test_average_evidence_round_difference_is_included():
    baseline = _load(BASELINE_RECORDS_PATH)
    comparison = _load(COMPARISON_RECORDS_PATH)
    baseline_rounds = evidence_round_stats(baseline).average
    comparison_rounds = evidence_round_stats(comparison).average
    assert baseline_rounds == pytest.approx(1.125, abs=0.01)
    assert comparison_rounds == pytest.approx(2.083, abs=0.01)
    assert comparison_rounds > baseline_rounds
