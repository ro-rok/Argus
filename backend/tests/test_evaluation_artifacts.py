"""M7.2 Phase 7 + M7.2 correction pass Fix 1/Fix 3 tests: whole-run atomic
artifact commit, duplicate-run rejection, cross-file validation, and baseline
lock semantics.

Uses pytest's `tmp_path` fixture for every write -- never commits a fixture-run
artifact under backend/evaluations/runs/. No live provider or infrastructure.
"""

import json

import pytest

from evaluations.artifacts import (
    EvaluationRunAlreadyExistsError,
    EvaluationRunValidationError,
    RunMetadata,
    build_run_metadata,
    finalize_and_write_evaluation_run,
    run_directory,
    validate_staged_run_directory,
    write_evaluation_run,
)
from evaluations.engine import (
    OFFLINE_FIXTURE_EVALUATOR_VERSION,
    RunModeViolationError,
    evaluate_records,
)
from evaluations.fixtures import ALL_FIXTURE_RECORDS, FIXTURE_RUN_ID
from evaluations.report import render_report
from evaluations.schemas import NOT_AVAILABLE, RESERVED_BASELINE_EVALUATOR_VERSION

RUN_KWARGS = dict(
    evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION,
    evaluation_run_id=FIXTURE_RUN_ID,
    dataset_version="fixture-v1",
    corpus_identifier="fixture-corpus",
    timestamp="2026-07-06T00:00:00Z",
    run_mode="offline_fixture",
)


@pytest.fixture(scope="module")
def evaluation_result():
    return evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)


@pytest.fixture(scope="module")
def metadata():
    return build_run_metadata(
        evaluation_run_id=FIXTURE_RUN_ID,
        timestamp="2026-07-06T00:00:00Z",
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION,
        dataset_version="fixture-v1",
        manifest_version="v1",
        corpus_identifier="fixture-corpus",
    )


@pytest.fixture(scope="module")
def report_markdown(evaluation_result, metadata):
    return render_report(evaluation_result.summary, metadata, evaluation_result.scored_records)


def _write(tmp_path, evaluation_result, metadata, report_markdown):
    return write_evaluation_run(
        tmp_path, records=evaluation_result.scored_records, summary=evaluation_result.summary,
        metadata=metadata, report_markdown=report_markdown,
    )


# ---------------------------------------------------------------------------
# RunMetadata / build_run_metadata
# ---------------------------------------------------------------------------


def test_build_run_metadata_falls_back_to_not_available_on_git_failure(tmp_path):
    md = build_run_metadata(
        evaluation_run_id="run-1", timestamp="2026-07-06T00:00:00Z",
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION, dataset_version="fixture-v1",
        manifest_version="v1", corpus_identifier="fixture-corpus", repo_root=tmp_path,
    )
    assert md.git_commit_sha == NOT_AVAILABLE
    assert md.model_provider_identifier == NOT_AVAILABLE


def test_build_run_metadata_finds_a_real_commit_sha_in_this_repo():
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[2]
    md = build_run_metadata(
        evaluation_run_id="run-1", timestamp="2026-07-06T00:00:00Z",
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION, dataset_version="fixture-v1",
        manifest_version="v1", corpus_identifier="fixture-corpus", repo_root=repo_root,
    )
    assert md.git_commit_sha != NOT_AVAILABLE
    assert len(md.git_commit_sha) == 40


def test_run_metadata_is_a_validated_pydantic_model():
    with pytest.raises(Exception):
        RunMetadata(evaluation_run_id="x")  # missing required fields


def test_run_directory_uses_the_preferred_layout(tmp_path):
    assert run_directory("run-123", runs_dir=tmp_path) == tmp_path / "run-123"


# ---------------------------------------------------------------------------
# Whole-run atomic commit (Fix 1)
# ---------------------------------------------------------------------------


def test_write_evaluation_run_creates_exactly_three_files(tmp_path, evaluation_result, metadata, report_markdown):
    paths = _write(tmp_path, evaluation_result, metadata, report_markdown)
    assert set(paths.keys()) == {"records", "summary", "report"}
    for path in paths.values():
        assert path.exists()
    run_dir = tmp_path / FIXTURE_RUN_ID
    assert sorted(p.name for p in run_dir.iterdir()) == ["records.json", "report.md", "summary.json"]


def test_final_directory_does_not_exist_until_staging_validation_succeeds(tmp_path, evaluation_result, metadata, report_markdown):
    run_dir = tmp_path / FIXTURE_RUN_ID
    assert not run_dir.exists()
    _write(tmp_path, evaluation_result, metadata, report_markdown)
    assert run_dir.exists()


def test_no_staging_directories_remain_after_success(tmp_path, evaluation_result, metadata, report_markdown):
    _write(tmp_path, evaluation_result, metadata, report_markdown)
    entries = [p.name for p in tmp_path.iterdir()]
    assert entries == [FIXTURE_RUN_ID]
    assert not any(name.startswith(".") for name in entries)


def test_records_json_round_trips(tmp_path, evaluation_result, metadata, report_markdown):
    paths = _write(tmp_path, evaluation_result, metadata, report_markdown)
    loaded = json.loads(paths["records"].read_text(encoding="utf-8"))
    assert len(loaded) == len(evaluation_result.scored_records)
    assert loaded[0]["incident_id"]


def test_summary_json_contains_metadata_and_summary(tmp_path, evaluation_result, metadata, report_markdown):
    paths = _write(tmp_path, evaluation_result, metadata, report_markdown)
    loaded = json.loads(paths["summary"].read_text(encoding="utf-8"))
    assert loaded["metadata"]["evaluation_run_id"] == FIXTURE_RUN_ID
    assert loaded["summary"]["evaluator_version"] == OFFLINE_FIXTURE_EVALUATOR_VERSION


# ---------------------------------------------------------------------------
# Duplicate-run rejection
# ---------------------------------------------------------------------------


def test_second_write_with_same_run_id_raises_and_changes_no_bytes(tmp_path, evaluation_result, metadata, report_markdown):
    paths = _write(tmp_path, evaluation_result, metadata, report_markdown)
    original_bytes = {name: path.read_bytes() for name, path in paths.items()}
    original_mtimes = {name: path.stat().st_mtime_ns for name, path in paths.items()}

    with pytest.raises(EvaluationRunAlreadyExistsError):
        _write(tmp_path, evaluation_result, metadata, report_markdown)

    for name, path in paths.items():
        assert path.read_bytes() == original_bytes[name]
        assert path.stat().st_mtime_ns == original_mtimes[name]


def test_duplicate_write_leaves_no_extra_staging_entries(tmp_path, evaluation_result, metadata, report_markdown):
    _write(tmp_path, evaluation_result, metadata, report_markdown)
    with pytest.raises(EvaluationRunAlreadyExistsError):
        _write(tmp_path, evaluation_result, metadata, report_markdown)
    assert [p.name for p in tmp_path.iterdir()] == [FIXTURE_RUN_ID]


# ---------------------------------------------------------------------------
# Staging cleanup and no-partial-commit on failure
# ---------------------------------------------------------------------------


def test_failure_while_writing_summary_json_leaves_no_final_directory(tmp_path, evaluation_result, metadata, report_markdown, monkeypatch):
    import evaluations.artifacts as artifacts_module

    original = artifacts_module._atomic_write_json
    call_count = {"n": 0}

    def _failing_write_json(path, data, *, artifact_name):
        call_count["n"] += 1
        if artifact_name == "summary.json":
            raise IOError("simulated failure writing summary.json")
        return original(path, data, artifact_name=artifact_name)

    monkeypatch.setattr(artifacts_module, "_atomic_write_json", _failing_write_json)
    with pytest.raises(IOError):
        _write(tmp_path, evaluation_result, metadata, report_markdown)

    assert not (tmp_path / FIXTURE_RUN_ID).exists()
    assert [p.name for p in tmp_path.iterdir()] == []  # staging directory cleaned up


def test_failure_while_writing_report_md_leaves_no_final_directory(tmp_path, evaluation_result, metadata, report_markdown, monkeypatch):
    import evaluations.artifacts as artifacts_module

    original = artifacts_module._atomic_write_text

    def _wrapper(path, content, *, artifact_name):
        if artifact_name == "report.md":
            raise IOError("simulated failure writing report.md")
        return original(path, content, artifact_name=artifact_name)

    monkeypatch.setattr(artifacts_module, "_atomic_write_text", _wrapper)
    with pytest.raises(IOError):
        _write(tmp_path, evaluation_result, metadata, report_markdown)

    assert not (tmp_path / FIXTURE_RUN_ID).exists()
    assert [p.name for p in tmp_path.iterdir()] == []


def test_staging_directories_are_cleaned_after_validation_failure(tmp_path, evaluation_result, metadata, report_markdown, monkeypatch):
    import evaluations.artifacts as artifacts_module

    def _always_fail(*args, **kwargs):
        raise EvaluationRunValidationError("simulated validation failure")

    monkeypatch.setattr(artifacts_module, "validate_staged_run_directory", _always_fail)
    with pytest.raises(EvaluationRunValidationError):
        _write(tmp_path, evaluation_result, metadata, report_markdown)

    assert [p.name for p in tmp_path.iterdir()] == []
    assert not (tmp_path / FIXTURE_RUN_ID).exists()


# ---------------------------------------------------------------------------
# Cross-file identity validation (direct unit tests of the validator)
# ---------------------------------------------------------------------------


def _write_staging_fixture(tmp_path, evaluation_result, metadata, report_markdown, *, corrupt=None):
    """Builds a valid staging directory by hand (bypassing write_evaluation_run's
    commit step) so individual validation failure modes can be tested in
    isolation. `corrupt` is an optional callable(staging_dir) -> None applied
    after the valid content is written."""
    staging_dir = tmp_path / "staging"
    staging_dir.mkdir()
    (staging_dir / "records.json").write_text(
        json.dumps([r.model_dump(mode="json") for r in evaluation_result.scored_records]), encoding="utf-8"
    )
    (staging_dir / "summary.json").write_text(
        json.dumps({"metadata": metadata.model_dump(mode="json"), "summary": evaluation_result.summary.model_dump(mode="json")}),
        encoding="utf-8",
    )
    (staging_dir / "report.md").write_text(report_markdown, encoding="utf-8")
    if corrupt is not None:
        corrupt(staging_dir)
    return staging_dir


def test_valid_staged_run_passes_validation(tmp_path, evaluation_result, metadata, report_markdown):
    staging_dir = _write_staging_fixture(tmp_path, evaluation_result, metadata, report_markdown)
    validate_staged_run_directory(
        staging_dir, expected_run_id=FIXTURE_RUN_ID, expected_evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION
    )  # must not raise


def test_invalid_record_data_prevents_commit(tmp_path, evaluation_result, metadata, report_markdown):
    def corrupt(staging_dir):
        (staging_dir / "records.json").write_text(json.dumps([{"incident_id": "x"}]), encoding="utf-8")  # missing required fields

    staging_dir = _write_staging_fixture(tmp_path, evaluation_result, metadata, report_markdown, corrupt=corrupt)
    with pytest.raises(EvaluationRunValidationError):
        validate_staged_run_directory(
            staging_dir, expected_run_id=FIXTURE_RUN_ID, expected_evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION
        )


def test_invalid_summary_data_prevents_commit(tmp_path, evaluation_result, metadata, report_markdown):
    def corrupt(staging_dir):
        (staging_dir / "summary.json").write_text(json.dumps({"metadata": {}, "summary": {"not_a_real_field": 1}}), encoding="utf-8")

    staging_dir = _write_staging_fixture(tmp_path, evaluation_result, metadata, report_markdown, corrupt=corrupt)
    with pytest.raises(EvaluationRunValidationError):
        validate_staged_run_directory(
            staging_dir, expected_run_id=FIXTURE_RUN_ID, expected_evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION
        )


def test_run_id_mismatch_prevents_commit(tmp_path, evaluation_result, metadata, report_markdown):
    staging_dir = _write_staging_fixture(tmp_path, evaluation_result, metadata, report_markdown)
    with pytest.raises(EvaluationRunValidationError):
        validate_staged_run_directory(
            staging_dir, expected_run_id="a-completely-different-run-id", expected_evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION
        )


def test_evaluator_version_mismatch_prevents_commit(tmp_path, evaluation_result, metadata, report_markdown):
    staging_dir = _write_staging_fixture(tmp_path, evaluation_result, metadata, report_markdown)
    with pytest.raises(EvaluationRunValidationError):
        validate_staged_run_directory(
            staging_dir, expected_run_id=FIXTURE_RUN_ID, expected_evaluator_version="some-other-version"
        )


def test_record_count_mismatch_prevents_commit(tmp_path, evaluation_result, metadata, report_markdown):
    def corrupt(staging_dir):
        records = json.loads((staging_dir / "records.json").read_text(encoding="utf-8"))
        (staging_dir / "records.json").write_text(json.dumps(records[:-1]), encoding="utf-8")  # drop one record

    staging_dir = _write_staging_fixture(tmp_path, evaluation_result, metadata, report_markdown, corrupt=corrupt)
    with pytest.raises(EvaluationRunValidationError):
        validate_staged_run_directory(
            staging_dir, expected_run_id=FIXTURE_RUN_ID, expected_evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION
        )


def test_unexpected_extra_staged_file_prevents_commit(tmp_path, evaluation_result, metadata, report_markdown):
    def corrupt(staging_dir):
        (staging_dir / "extra_file.txt").write_text("unexpected", encoding="utf-8")

    staging_dir = _write_staging_fixture(tmp_path, evaluation_result, metadata, report_markdown, corrupt=corrupt)
    with pytest.raises(EvaluationRunValidationError):
        validate_staged_run_directory(
            staging_dir, expected_run_id=FIXTURE_RUN_ID, expected_evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION
        )


def test_missing_expected_file_prevents_commit(tmp_path, evaluation_result, metadata, report_markdown):
    def corrupt(staging_dir):
        (staging_dir / "report.md").unlink()

    staging_dir = _write_staging_fixture(tmp_path, evaluation_result, metadata, report_markdown, corrupt=corrupt)
    with pytest.raises(EvaluationRunValidationError):
        validate_staged_run_directory(
            staging_dir, expected_run_id=FIXTURE_RUN_ID, expected_evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION
        )


def test_run_id_and_evaluator_version_mismatch_via_public_api(tmp_path, evaluation_result, metadata, report_markdown):
    """Realistic misuse via the public write path: a summary whose
    evaluation_run_id disagrees with the records passed alongside it."""
    from evaluations.schemas import EvaluationRunSummary

    mismatched_summary = evaluation_result.summary.model_copy(update={"evaluation_run_id": "a-different-run-id"})
    with pytest.raises(EvaluationRunValidationError):
        write_evaluation_run(
            tmp_path, records=evaluation_result.scored_records, summary=mismatched_summary,
            metadata=metadata, report_markdown=report_markdown,
        )
    assert [p.name for p in tmp_path.iterdir()] == []


def test_record_count_mismatch_via_public_api(tmp_path, evaluation_result, metadata, report_markdown):
    mismatched_summary = evaluation_result.summary.model_copy(update={"incident_count": 999})
    with pytest.raises(EvaluationRunValidationError):
        write_evaluation_run(
            tmp_path, records=evaluation_result.scored_records, summary=mismatched_summary,
            metadata=metadata, report_markdown=report_markdown,
        )
    assert [p.name for p in tmp_path.iterdir()] == []


# ---------------------------------------------------------------------------
# Secrets
# ---------------------------------------------------------------------------


def test_write_refuses_content_containing_forbidden_secret_like_substrings(tmp_path):
    from evaluations.artifacts import _atomic_write_json

    with pytest.raises(ValueError):
        _atomic_write_json(tmp_path / "bad.json", {"mongo_uri": "mongodb+srv://user:pass@cluster"}, artifact_name="bad.json")
    assert not (tmp_path / "bad.json").exists()


def test_write_does_not_false_positive_on_benign_words_like_token_or_during(tmp_path):
    from evaluations.artifacts import _atomic_write_text

    _atomic_write_text(tmp_path / "ok.md", "token usage grew during the traffic spike", artifact_name="ok.md")
    assert (tmp_path / "ok.md").read_text(encoding="utf-8") == "token usage grew during the traffic spike"


def test_metadata_never_includes_forbidden_fields_by_construction(metadata):
    serialized = json.dumps(metadata.model_dump())
    for forbidden in ("api_key", "password", "connection_string", "mongodb://", "redis://"):
        assert forbidden not in serialized.lower()


# ---------------------------------------------------------------------------
# M7.2 correction pass, Fix 3: baseline finalization
# ---------------------------------------------------------------------------


def test_fixture_run_finalization_remains_non_baseline_and_unlocked(tmp_path, metadata):
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    paths = finalize_and_write_evaluation_run(
        tmp_path, run_mode="offline_fixture", records=result.scored_records,
        summary=result.summary, metadata=metadata,
    )
    persisted = json.loads(paths["summary"].read_text(encoding="utf-8"))
    assert persisted["summary"]["is_baseline"] is False
    assert persisted["summary"]["baseline_locked"] is False
    report_text = paths["report"].read_text(encoding="utf-8")
    assert "- **Is baseline:** False" in report_text
    assert "- **Baseline locked:** False" in report_text


def _build_baseline_result_and_metadata():
    baseline_kwargs = {**RUN_KWARGS, "evaluator_version": RESERVED_BASELINE_EVALUATOR_VERSION, "run_mode": "live_baseline"}
    result = evaluate_records(ALL_FIXTURE_RECORDS, **baseline_kwargs)
    baseline_metadata = build_run_metadata(
        evaluation_run_id=FIXTURE_RUN_ID, timestamp="2026-07-06T00:00:00Z",
        evaluator_version=RESERVED_BASELINE_EVALUATOR_VERSION, dataset_version="fixture-v1",
        manifest_version="v1", corpus_identifier="fixture-corpus",
    )
    return result, baseline_metadata


def test_successfully_persisted_live_baseline_is_locked(tmp_path):
    result, baseline_metadata = _build_baseline_result_and_metadata()
    assert result.summary.baseline_locked is False  # pre-persistence: never locked

    paths = finalize_and_write_evaluation_run(
        tmp_path, run_mode="live_baseline", records=result.scored_records,
        summary=result.summary, metadata=baseline_metadata,
    )
    persisted = json.loads(paths["summary"].read_text(encoding="utf-8"))
    assert persisted["summary"]["is_baseline"] is True
    assert persisted["summary"]["baseline_locked"] is True


def test_failed_persistence_does_not_produce_a_locked_baseline_directory(tmp_path, monkeypatch):
    import evaluations.artifacts as artifacts_module

    result, baseline_metadata = _build_baseline_result_and_metadata()

    def _always_fail(*args, **kwargs):
        raise EvaluationRunValidationError("simulated failure")

    monkeypatch.setattr(artifacts_module, "validate_staged_run_directory", _always_fail)
    with pytest.raises(EvaluationRunValidationError):
        finalize_and_write_evaluation_run(
            tmp_path, run_mode="live_baseline", records=result.scored_records,
            summary=result.summary, metadata=baseline_metadata,
        )
    assert not (tmp_path / FIXTURE_RUN_ID).exists()
    assert [p.name for p in tmp_path.iterdir()] == []


def test_duplicate_baseline_write_is_rejected(tmp_path):
    result, baseline_metadata = _build_baseline_result_and_metadata()

    finalize_and_write_evaluation_run(
        tmp_path, run_mode="live_baseline", records=result.scored_records,
        summary=result.summary, metadata=baseline_metadata,
    )
    with pytest.raises(EvaluationRunAlreadyExistsError):
        finalize_and_write_evaluation_run(
            tmp_path, run_mode="live_baseline", records=result.scored_records,
            summary=result.summary, metadata=baseline_metadata,
        )


def test_finalize_rejects_live_baseline_mode_with_non_baseline_summary(tmp_path, evaluation_result, metadata):
    """Defense in depth: even if a caller mismatches run_mode vs. the summary
    it built, finalize must not silently trust the mode string."""
    with pytest.raises(RunModeViolationError):
        finalize_and_write_evaluation_run(
            tmp_path, run_mode="live_baseline", records=evaluation_result.scored_records,
            summary=evaluation_result.summary,  # is_baseline=False, evaluator_version != reserved
            metadata=metadata,
        )


def test_write_evaluation_run_refuses_a_hand_constructed_locked_summary(tmp_path):
    """The general/mutable-looking write_evaluation_run() path must never
    accept a pre-locked summary directly -- baseline_locked=True may only be
    produced by finalize_and_write_evaluation_run(), immediately before
    staging. This is the exact gap Fix 3 closes: a caller hand-building an
    already-locked summary and persisting it through the general path."""
    baseline_kwargs = {**RUN_KWARGS, "evaluator_version": RESERVED_BASELINE_EVALUATOR_VERSION, "run_mode": "live_baseline"}
    result = evaluate_records(ALL_FIXTURE_RECORDS, **baseline_kwargs)
    hand_locked_summary = result.summary.model_copy(update={"baseline_locked": True})
    baseline_metadata = build_run_metadata(
        evaluation_run_id=FIXTURE_RUN_ID, timestamp="2026-07-06T00:00:00Z",
        evaluator_version=RESERVED_BASELINE_EVALUATOR_VERSION, dataset_version="fixture-v1",
        manifest_version="v1", corpus_identifier="fixture-corpus",
    )
    with pytest.raises(RunModeViolationError):
        write_evaluation_run(
            tmp_path, records=result.scored_records, summary=hand_locked_summary,
            metadata=baseline_metadata, report_markdown="# report",
        )
    assert list(tmp_path.iterdir()) == []


def test_finalize_rejects_already_locked_summary_passed_in(tmp_path):
    """A caller must never be able to pass a pre-locked summary and have it
    silently accepted -- locking is finalize's job alone. The invariant check
    happens before any filesystem access, so no directory is created."""
    baseline_kwargs = {**RUN_KWARGS, "evaluator_version": RESERVED_BASELINE_EVALUATOR_VERSION, "run_mode": "live_baseline"}
    result = evaluate_records(ALL_FIXTURE_RECORDS, **baseline_kwargs)
    already_locked = result.summary.model_copy(update={"baseline_locked": True})
    with pytest.raises(RunModeViolationError):
        finalize_and_write_evaluation_run(
            tmp_path, run_mode="live_baseline", records=result.scored_records,
            summary=already_locked, metadata=None,
        )
    assert list(tmp_path.iterdir()) == []


# ---------------------------------------------------------------------------
# M7.2 final correction pass, Fix 1: persisted baseline report consistency
# ---------------------------------------------------------------------------


def test_live_baseline_finalization_renders_from_the_locked_summary(tmp_path):
    """The report_renderer must receive summary_to_persist (baseline_locked
    already True), never the pre-persistence summary the caller built."""
    result, baseline_metadata = _build_baseline_result_and_metadata()
    seen = {}

    def _capturing_renderer(summary, metadata, records):
        seen["is_baseline"] = summary.is_baseline
        seen["baseline_locked"] = summary.baseline_locked
        from evaluations.report import render_report

        return render_report(summary, metadata, records)

    finalize_and_write_evaluation_run(
        tmp_path, run_mode="live_baseline", records=result.scored_records,
        summary=result.summary, metadata=baseline_metadata, report_renderer=_capturing_renderer,
    )
    assert seen == {"is_baseline": True, "baseline_locked": True}


def test_persisted_baseline_report_and_summary_agree_on_every_identity_field(tmp_path):
    result, baseline_metadata = _build_baseline_result_and_metadata()
    paths = finalize_and_write_evaluation_run(
        tmp_path, run_mode="live_baseline", records=result.scored_records,
        summary=result.summary, metadata=baseline_metadata,
    )
    persisted_summary = json.loads(paths["summary"].read_text(encoding="utf-8"))["summary"]
    report_text = paths["report"].read_text(encoding="utf-8")

    assert f"- **Evaluation run ID:** {persisted_summary['evaluation_run_id']}" in report_text
    assert f"- **Evaluator version:** {persisted_summary['evaluator_version']}" in report_text
    assert f"- **Is baseline:** {persisted_summary['is_baseline']}" in report_text
    assert f"- **Baseline locked:** {persisted_summary['baseline_locked']}" in report_text
    assert f"- **Dataset version:** {persisted_summary['dataset_version']}" in report_text
    assert f"- **Corpus identifier:** {persisted_summary['corpus_identifier']}" in report_text
    assert f"- **Incident count:** {persisted_summary['incident_count']}" in report_text
    assert f"- **Scored incident count:** {persisted_summary['scored_incident_count']}" in report_text
    assert f"- **Evaluation error count:** {persisted_summary['evaluation_error_count']}" in report_text

    assert persisted_summary["is_baseline"] is True
    assert persisted_summary["baseline_locked"] is True


def test_deliberately_stale_report_text_fails_staged_validation(tmp_path, evaluation_result, metadata):
    """A report_renderer that returns text disagreeing with the summary being
    persisted (simulating the exact original Fix 1 defect) must be caught by
    validate_staged_run_directory()'s report-identity cross-check before any
    final directory is created."""

    def _stale_renderer(summary, metadata, records):
        return "# Argus M7 Evaluation Report\n\n- **Baseline locked:** False\n"

    with pytest.raises(EvaluationRunValidationError):
        finalize_and_write_evaluation_run(
            tmp_path, run_mode="offline_fixture", records=evaluation_result.scored_records,
            summary=evaluation_result.summary, metadata=metadata, report_renderer=_stale_renderer,
        )
    assert not (tmp_path / FIXTURE_RUN_ID).exists()
    assert [p.name for p in tmp_path.iterdir()] == []


def test_validate_staged_run_directory_rejects_a_hand_corrupted_report_identity_line(
    tmp_path, evaluation_result, metadata
):
    """Direct unit test of the report-identity cross-check, independent of
    finalize -- a staged report.md whose 'Baseline locked' line disagrees with
    the staged (and validly-parseable) summary.json must fail validation."""
    from evaluations.report import render_report

    good_report = render_report(evaluation_result.summary, metadata, evaluation_result.scored_records)
    corrupted_report = good_report.replace("- **Baseline locked:** False", "- **Baseline locked:** True")
    assert corrupted_report != good_report  # sanity: the replace actually did something

    staging_dir = tmp_path / "staging"
    staging_dir.mkdir()
    (staging_dir / "records.json").write_text(
        json.dumps([r.model_dump(mode="json") for r in evaluation_result.scored_records]), encoding="utf-8"
    )
    (staging_dir / "summary.json").write_text(
        json.dumps({"metadata": metadata.model_dump(mode="json"), "summary": evaluation_result.summary.model_dump(mode="json")}),
        encoding="utf-8",
    )
    (staging_dir / "report.md").write_text(corrupted_report, encoding="utf-8")

    with pytest.raises(EvaluationRunValidationError):
        validate_staged_run_directory(
            staging_dir, expected_run_id=FIXTURE_RUN_ID, expected_evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION
        )


def test_fixture_reports_remain_non_baseline_and_unlocked_end_to_end(tmp_path):
    """Explicit end-to-end proof (not just field assertions on the in-memory
    summary) that a fixture run's persisted report and summary both agree on
    is_baseline=False, baseline_locked=False."""
    result = evaluate_records(ALL_FIXTURE_RECORDS, **RUN_KWARGS)
    metadata = build_run_metadata(
        evaluation_run_id=FIXTURE_RUN_ID, timestamp="2026-07-06T00:00:00Z",
        evaluator_version=OFFLINE_FIXTURE_EVALUATOR_VERSION, dataset_version="fixture-v1",
        manifest_version="v1", corpus_identifier="fixture-corpus",
    )
    paths = finalize_and_write_evaluation_run(
        tmp_path, run_mode="offline_fixture", records=result.scored_records,
        summary=result.summary, metadata=metadata,
    )
    persisted_summary = json.loads(paths["summary"].read_text(encoding="utf-8"))["summary"]
    report_text = paths["report"].read_text(encoding="utf-8")
    assert persisted_summary["is_baseline"] is False
    assert persisted_summary["baseline_locked"] is False
    assert "- **Is baseline:** False" in report_text
    assert "- **Baseline locked:** False" in report_text
