"""M7 post-baseline integrity pass, Part 2 + Part 3: immutable erratum package
writer and typed provenance models.

Every test writes under pytest's `tmp_path` -- never into the real
`backend/evaluations/errata/` directory, and never touches
`backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/`. No live
provider/infrastructure call anywhere in this file (`capture_git_provenance`/
`capture_runtime_provenance` only run local `git`/`sys`/`platform` calls,
which are exercised here against the real repo root but make no network call).
"""

import json

import pytest
from pydantic import ValidationError

from evaluations.errata import (
    BaselineProvenance,
    ErratumAlreadyExistsError,
    ErratumValidationError,
    FileHash,
    GitProvenance,
    RuntimeProvenance,
    capture_git_provenance,
    capture_runtime_provenance,
    hash_files,
    sha256_file,
    write_erratum_package,
)

REPO_ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]


def _sample_provenance(run_id: str = "sample-run") -> BaselineProvenance:
    return BaselineProvenance(
        evaluation_run_id=run_id,
        evaluator_version="ARGUS_E2E_BASELINE_V1",
        artifact_hashes=[FileHash(path="records.json", sha256="a" * 64, size_bytes=10)],
        evaluator_input_hashes=[FileHash(path="manifest.json", sha256="b" * 64, size_bytes=20)],
        git=GitProvenance(recorded_head_sha="abc", current_head_sha="abc", working_tree_clean=True, dirty_paths=[], untracked_paths=[]),
        runtime=RuntimeProvenance(python_version="3.13.0", platform="Windows", command="pytest", package_lock_hash=None, dependency_snapshot_hash=None),
        corpus_identifier="static-chunks-v1-deadbeef",
        limitations=["example limitation"],
    )


def test_sha256_file_matches_actual_bytes(tmp_path):
    path = tmp_path / "example.txt"
    path.write_text("hello world", encoding="utf-8")
    result = sha256_file(path)
    import hashlib

    assert result.sha256 == hashlib.sha256(b"hello world").hexdigest()
    assert result.size_bytes == len(b"hello world")


def test_hash_files_skips_missing_paths(tmp_path):
    present = tmp_path / "present.txt"
    present.write_text("x", encoding="utf-8")
    missing = tmp_path / "missing.txt"
    results = hash_files([present, missing])
    assert len(results) == 1
    assert results[0].path == str(present)


def test_baseline_provenance_forbids_unknown_fields():
    _sample_provenance()  # sanity: valid construction succeeds
    with pytest.raises(ValidationError):
        BaselineProvenance(**{**_sample_provenance().model_dump(mode="python"), "unexpected_field": "oops"})


def test_write_erratum_package_creates_expected_files(tmp_path):
    errata_dir = tmp_path / "errata"
    paths = write_erratum_package(
        errata_dir, run_id="sample-run", erratum_markdown="# Erratum\n\nSome content.\n",
        provenance=_sample_provenance(), failure_analysis_markdown="# Failure analysis\n\nSome content.\n",
    )
    assert paths["erratum"].read_text(encoding="utf-8").startswith("# Erratum")
    assert paths["failure_analysis"].read_text(encoding="utf-8").startswith("# Failure analysis")
    parsed = json.loads(paths["provenance"].read_text(encoding="utf-8"))
    assert parsed["evaluation_run_id"] == "sample-run"


def test_write_erratum_package_rejects_overwrite(tmp_path):
    errata_dir = tmp_path / "errata"
    write_erratum_package(errata_dir, run_id="sample-run", erratum_markdown="a", provenance=_sample_provenance(), failure_analysis_markdown="a")
    with pytest.raises(ErratumAlreadyExistsError):
        write_erratum_package(errata_dir, run_id="sample-run", erratum_markdown="b", provenance=_sample_provenance(), failure_analysis_markdown="b")
    # the original content must survive the rejected second attempt
    assert (errata_dir / "sample-run" / "ERRATUM.md").read_text(encoding="utf-8") == "a"


def test_write_erratum_package_commits_atomically_no_staging_dir_left_behind(tmp_path):
    errata_dir = tmp_path / "errata"
    write_erratum_package(errata_dir, run_id="sample-run", erratum_markdown="a", provenance=_sample_provenance(), failure_analysis_markdown="a")
    remaining = list(errata_dir.iterdir())
    assert remaining == [errata_dir / "sample-run"]


def test_write_erratum_package_rejects_unsafe_run_id(tmp_path):
    errata_dir = tmp_path / "errata"
    with pytest.raises(ErratumValidationError):
        write_erratum_package(errata_dir, run_id="../escape", erratum_markdown="a", provenance=_sample_provenance(run_id="../escape"), failure_analysis_markdown="a")


def test_capture_git_provenance_reads_real_repo_state_without_network_call():
    provenance = capture_git_provenance(REPO_ROOT, recorded_head_sha="deadbeef")
    assert provenance.recorded_head_sha == "deadbeef"
    assert len(provenance.current_head_sha) in (0, 40) or provenance.current_head_sha == "not_available"
    assert isinstance(provenance.working_tree_clean, bool)
    assert isinstance(provenance.dirty_paths, list)
    assert isinstance(provenance.untracked_paths, list)


def test_capture_runtime_provenance_reads_local_environment_only():
    provenance = capture_runtime_provenance(REPO_ROOT, command="pytest backend/tests -q")
    assert provenance.command == "pytest backend/tests -q"
    assert "3." in provenance.python_version
    assert provenance.platform
