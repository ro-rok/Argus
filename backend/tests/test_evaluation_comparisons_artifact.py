"""M7.4 comparison benchmark: `evaluations.comparisons` -- the atomic
five-file bundle writer. Every test writes under `tmp_path`, never into the
real `backend/evaluations/comparisons/` directory, and never touches
`runs/`/`errata/`. No live provider call anywhere in this file.
"""

import json

import pytest

from evaluations.comparisons import ComparisonRunAlreadyExistsError, ComparisonRunValidationError, write_comparison_run


def _valid_v1_summary_payload(run_id: str = "sample-comparison", *, is_baseline=False, baseline_locked=False) -> dict:
    return {
        "metadata": {"evaluation_run_id": run_id, "timestamp": "t"},
        "summary": {
            "evaluation_run_id": run_id, "evaluator_version": "ARGUS_E2E_CAUSAL_COMPARISON_V1",
            "is_baseline": is_baseline, "baseline_locked": baseline_locked, "incident_count": 25,
        },
    }


_VALID_REPORT = "# Comparison report\n\nSame-25 limitation: this is not an unbiased holdout.\n"


def _write(comparisons_dir, run_id="sample-comparison", *, report=_VALID_REPORT, v1_summary=None):
    return write_comparison_run(
        comparisons_dir, run_id=run_id, records_payload=[{"incident_id": "INC-001"}],
        v1_summary_payload=v1_summary or _valid_v1_summary_payload(run_id), structured_summary_payload={"root_cause_hit_at_1": 0.5},
        paired_analysis_payload={"both_correct": 1}, report_markdown=report,
    )


def test_write_comparison_run_creates_expected_files(tmp_path):
    comparisons_dir = tmp_path / "comparisons"
    paths = _write(comparisons_dir)
    assert json.loads(paths["records"].read_text(encoding="utf-8")) == [{"incident_id": "INC-001"}]
    assert paths["comparison_report"].read_text(encoding="utf-8") == _VALID_REPORT


def test_write_comparison_run_rejects_overwrite(tmp_path):
    comparisons_dir = tmp_path / "comparisons"
    _write(comparisons_dir)
    with pytest.raises(ComparisonRunAlreadyExistsError):
        _write(comparisons_dir)


def test_write_comparison_run_commits_atomically_no_staging_dir_left_behind(tmp_path):
    comparisons_dir = tmp_path / "comparisons"
    _write(comparisons_dir)
    assert list(comparisons_dir.iterdir()) == [comparisons_dir / "sample-comparison"]


def test_write_comparison_run_rejects_is_baseline_true(tmp_path):
    comparisons_dir = tmp_path / "comparisons"
    with pytest.raises(ComparisonRunValidationError, match="replacement baseline"):
        _write(comparisons_dir, v1_summary=_valid_v1_summary_payload(is_baseline=True))


def test_write_comparison_run_rejects_baseline_locked_true(tmp_path):
    comparisons_dir = tmp_path / "comparisons"
    with pytest.raises(ComparisonRunValidationError, match="replacement baseline"):
        _write(comparisons_dir, v1_summary=_valid_v1_summary_payload(baseline_locked=True))


def test_write_comparison_run_rejects_report_missing_same_25_limitation(tmp_path):
    comparisons_dir = tmp_path / "comparisons"
    with pytest.raises(ComparisonRunValidationError, match="same-25"):
        _write(comparisons_dir, report="# Comparison report\n\nNo limitation section here.\n")


def test_write_comparison_run_rejects_run_id_mismatch(tmp_path):
    comparisons_dir = tmp_path / "comparisons"
    with pytest.raises(ComparisonRunValidationError):
        _write(comparisons_dir, run_id="run-a", v1_summary=_valid_v1_summary_payload("run-b"))


def test_write_comparison_run_rejects_unsafe_run_id(tmp_path):
    comparisons_dir = tmp_path / "comparisons"
    with pytest.raises(ComparisonRunValidationError):
        _write(comparisons_dir, run_id="../escape", v1_summary=_valid_v1_summary_payload("../escape"))


def test_never_touches_runs_or_errata_directories(tmp_path):
    comparisons_dir = tmp_path / "comparisons"
    _write(comparisons_dir)
    assert not (tmp_path / "runs").exists()
    assert not (tmp_path / "errata").exists()
