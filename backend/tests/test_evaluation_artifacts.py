"""M7.2 Phase 7 tests: run metadata + atomic artifact writing.

Uses pytest's `tmp_path` fixture for every write -- never commits a fixture-run
artifact under backend/evaluations/runs/. No live provider or infrastructure.
"""

import json

import pytest

from evaluations.artifacts import (
    RunMetadata,
    build_run_metadata,
    run_directory,
    write_evaluation_run,
)
from evaluations.engine import OFFLINE_FIXTURE_EVALUATOR_VERSION, evaluate_records
from evaluations.fixtures import ALL_FIXTURE_RECORDS
from evaluations.report import render_report
from evaluations.schemas import NOT_AVAILABLE


@pytest.fixture(scope="module")
def evaluation_result():
    return evaluate_records(
        ALL_FIXTURE_RECORDS,
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION,
        evaluation_run_id="test-run-artifacts",
        dataset_version="fixture-v1",
        corpus_identifier="fixture-corpus",
        timestamp="2026-07-06T00:00:00Z",
    )


@pytest.fixture(scope="module")
def metadata():
    return build_run_metadata(
        evaluation_run_id="test-run-artifacts",
        timestamp="2026-07-06T00:00:00Z",
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION,
        dataset_version="fixture-v1",
        manifest_version="v1",
        corpus_identifier="fixture-corpus",
    )


def test_build_run_metadata_falls_back_to_not_available_on_git_failure(tmp_path):
    metadata = build_run_metadata(
        evaluation_run_id="run-1",
        timestamp="2026-07-06T00:00:00Z",
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION,
        dataset_version="fixture-v1",
        manifest_version="v1",
        corpus_identifier="fixture-corpus",
        repo_root=tmp_path,  # not a git repo -- must not raise
    )
    assert metadata.git_commit_sha == NOT_AVAILABLE
    assert metadata.model_provider_identifier == NOT_AVAILABLE


def test_build_run_metadata_finds_a_real_commit_sha_in_this_repo():
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[2]
    metadata = build_run_metadata(
        evaluation_run_id="run-1",
        timestamp="2026-07-06T00:00:00Z",
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION,
        dataset_version="fixture-v1",
        manifest_version="v1",
        corpus_identifier="fixture-corpus",
        repo_root=repo_root,
    )
    assert metadata.git_commit_sha != NOT_AVAILABLE
    assert len(metadata.git_commit_sha) == 40  # full SHA-1 hex digest


def test_run_directory_uses_the_preferred_layout(tmp_path):
    run_dir = run_directory("run-123", runs_dir=tmp_path)
    assert run_dir == tmp_path / "run-123"


def test_write_evaluation_run_creates_exactly_three_files(tmp_path, evaluation_result, metadata):
    report_markdown = render_report(evaluation_result.summary, metadata, evaluation_result.scored_records)
    run_dir = tmp_path / "run-123"
    paths = write_evaluation_run(
        run_dir,
        records=[r.model_dump() for r in evaluation_result.scored_records],
        summary=evaluation_result.summary.model_dump(),
        metadata=metadata,
        report_markdown=report_markdown,
    )
    assert set(paths.keys()) == {"records", "summary", "report"}
    for path in paths.values():
        assert path.exists()
    assert sorted(p.name for p in run_dir.iterdir()) == ["records.json", "report.md", "summary.json"]


def test_records_json_round_trips(tmp_path, evaluation_result, metadata):
    report_markdown = render_report(evaluation_result.summary, metadata, evaluation_result.scored_records)
    run_dir = tmp_path / "run-124"
    paths = write_evaluation_run(
        run_dir,
        records=[r.model_dump() for r in evaluation_result.scored_records],
        summary=evaluation_result.summary.model_dump(),
        metadata=metadata,
        report_markdown=report_markdown,
    )
    loaded = json.loads(paths["records"].read_text(encoding="utf-8"))
    assert len(loaded) == len(evaluation_result.scored_records)
    assert loaded[0]["incident_id"]


def test_summary_json_contains_metadata_and_summary(tmp_path, evaluation_result, metadata):
    report_markdown = render_report(evaluation_result.summary, metadata, evaluation_result.scored_records)
    run_dir = tmp_path / "run-125"
    paths = write_evaluation_run(
        run_dir,
        records=[r.model_dump() for r in evaluation_result.scored_records],
        summary=evaluation_result.summary.model_dump(),
        metadata=metadata,
        report_markdown=report_markdown,
    )
    loaded = json.loads(paths["summary"].read_text(encoding="utf-8"))
    assert loaded["metadata"]["evaluation_run_id"] == "test-run-artifacts"
    assert loaded["summary"]["evaluator_version"] == OFFLINE_FIXTURE_EVALUATOR_VERSION


def test_no_temp_files_left_behind_after_a_successful_write(tmp_path, evaluation_result, metadata):
    report_markdown = render_report(evaluation_result.summary, metadata, evaluation_result.scored_records)
    run_dir = tmp_path / "run-126"
    write_evaluation_run(
        run_dir,
        records=[r.model_dump() for r in evaluation_result.scored_records],
        summary=evaluation_result.summary.model_dump(),
        metadata=metadata,
        report_markdown=report_markdown,
    )
    names = [p.name for p in run_dir.iterdir()]
    assert not any(name.endswith(".tmp") for name in names)


def test_write_refuses_content_containing_forbidden_secret_like_substrings(tmp_path):
    from evaluations.artifacts import _atomic_write_json

    with pytest.raises(ValueError):
        _atomic_write_json(tmp_path / "bad.json", {"mongo_uri": "mongodb+srv://user:pass@cluster"}, artifact_name="bad.json")
    assert not (tmp_path / "bad.json").exists()


def test_write_does_not_false_positive_on_benign_words_like_token_or_during(tmp_path):
    from evaluations.artifacts import _atomic_write_text

    # "token" (metric name) and "during" (contains "uri" as a substring) must
    # never trip the secret-scrubbing check.
    _atomic_write_text(tmp_path / "ok.md", "token usage grew during the traffic spike", artifact_name="ok.md")
    assert (tmp_path / "ok.md").read_text(encoding="utf-8") == "token usage grew during the traffic spike"


def test_metadata_never_includes_forbidden_fields_by_construction(metadata):
    serialized = json.dumps(metadata.as_dict())
    for forbidden in ("api_key", "password", "connection_string", "mongodb://", "redis://"):
        assert forbidden not in serialized.lower()
