"""M7 post-baseline integrity pass, Part 2 + Part 3: immutable external erratum
packages for already-frozen evaluation baselines.

`ARGUS_E2E_BASELINE_V1`'s own three-file bundle
(`backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/{records,summary}.json`,
`report.md`) is never modified by this module -- an erratum is a SEPARATE,
independently immutable directory under `backend/evaluations/errata/<run_id>/`
that documents corrections/limitations discovered *after* a baseline was
frozen, without touching the baseline itself. This mirrors, at a smaller
scale, the same stage-validate-atomic-rename discipline
`evaluations.artifacts` already uses for the baseline bundle itself:

  errata/<run_id>/                       <- final, immutable once created
  errata/.<run_id>.staging-<random>/     <- private, transient

A final erratum directory that already exists is never overwritten, appended
to, or partially updated -- `ErratumAlreadyExistsError` is raised instead,
exactly like `evaluations.artifacts.EvaluationRunAlreadyExistsError`.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Literal

from evaluations.metric_schemas import StrictEvaluationModel

DEFAULT_ERRATA_DIR = Path(__file__).resolve().parent / "errata"

_EXPECTED_ERRATUM_FILES = {"ERRATUM.md", "provenance.json", "failure-analysis.md"}


class ErratumAlreadyExistsError(Exception):
    """Raised when a final erratum directory for this run ID already exists.
    Never compare-and-overwrite, append, or delete."""


class ErratumValidationError(Exception):
    """Raised when the staged erratum fails validation. The staging directory
    is removed and the final directory is never created."""


# ---------------------------------------------------------------------------
# Part 3: typed provenance models.
# ---------------------------------------------------------------------------


class FileHash(StrictEvaluationModel):
    path: str
    sha256: str
    size_bytes: int


class GitProvenance(StrictEvaluationModel):
    recorded_head_sha: str
    current_head_sha: str
    working_tree_clean: bool
    dirty_paths: list[str]
    untracked_paths: list[str]


class RuntimeProvenance(StrictEvaluationModel):
    python_version: str
    platform: str
    command: str
    package_lock_hash: str | None
    dependency_snapshot_hash: str | None


class BaselineProvenance(StrictEvaluationModel):
    evaluation_run_id: str
    evaluator_version: str
    artifact_hashes: list[FileHash]
    evaluator_input_hashes: list[FileHash]
    git: GitProvenance
    runtime: RuntimeProvenance
    corpus_identifier: str
    limitations: list[str]


# ---------------------------------------------------------------------------
# Hashing helpers.
# ---------------------------------------------------------------------------


def sha256_file(path: Path) -> FileHash:
    data = path.read_bytes()
    return FileHash(path=str(path), sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data))


def hash_files(paths: list[Path]) -> list[FileHash]:
    """Hashes every path that exists; silently skips a path that doesn't
    (e.g. an optional lock file) rather than failing the whole provenance
    capture over one missing, non-load-bearing file. Callers that need a hash
    to be mandatory should check the returned list's length themselves."""
    return [sha256_file(p) for p in paths if p.is_file()]


# ---------------------------------------------------------------------------
# Git / runtime provenance capture (read-only; no live provider/service call).
# ---------------------------------------------------------------------------


def capture_git_provenance(repo_root: Path, *, recorded_head_sha: str) -> GitProvenance:
    def _run(*args: str) -> str:
        result = subprocess.run(["git", *args], cwd=str(repo_root), capture_output=True, text=True, timeout=10, check=False)
        return result.stdout.strip() if result.returncode == 0 else ""

    current_head_sha = _run("rev-parse", "HEAD") or "not_available"
    status_lines = [line for line in _run("status", "--porcelain").splitlines() if line.strip()]
    dirty_paths = sorted({line[3:] for line in status_lines if not line.startswith("??")})
    untracked_paths = sorted({line[3:] for line in status_lines if line.startswith("??")})

    return GitProvenance(
        recorded_head_sha=recorded_head_sha,
        current_head_sha=current_head_sha,
        working_tree_clean=(len(status_lines) == 0),
        dirty_paths=dirty_paths,
        untracked_paths=untracked_paths,
    )


def capture_runtime_provenance(repo_root: Path, *, command: str) -> RuntimeProvenance:
    import platform as platform_module

    lock_path = repo_root / "uv.lock"
    package_lock_hash = sha256_file(lock_path).sha256 if lock_path.is_file() else None

    dependency_paths = [p for p in (repo_root / "requirements.txt", repo_root / "backend" / "requirements.txt") if p.is_file()]
    dependency_snapshot_hash = None
    if dependency_paths:
        combined = b"".join(p.read_bytes() for p in sorted(dependency_paths, key=str))
        dependency_snapshot_hash = hashlib.sha256(combined).hexdigest()

    return RuntimeProvenance(
        python_version=sys.version,
        platform=platform_module.platform(),
        command=command,
        package_lock_hash=package_lock_hash,
        dependency_snapshot_hash=dependency_snapshot_hash,
    )


# ---------------------------------------------------------------------------
# Atomic staging writer.
# ---------------------------------------------------------------------------


def _validate_run_id_component(run_id: str) -> None:
    import re

    if not run_id or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", run_id):
        raise ErratumValidationError(f"run_id {run_id!r} is not a safe path component")


def write_erratum_package(
    errata_dir: Path,
    *,
    run_id: str,
    erratum_markdown: str,
    provenance: BaselineProvenance,
    failure_analysis_markdown: str,
) -> dict[str, Path]:
    """Stages `ERRATUM.md` / `provenance.json` / `failure-analysis.md` in a
    private sibling directory, validates them (provenance re-parses through
    the real Pydantic model; exactly the three expected files are present),
    and only then atomically renames the staging directory into
    `errata_dir/run_id`. Raises `ErratumAlreadyExistsError` if that directory
    already exists -- never overwritten, appended to, or partially updated.
    """
    _validate_run_id_component(run_id)

    final_dir = errata_dir / run_id
    if final_dir.exists():
        raise ErratumAlreadyExistsError(f"erratum for {run_id!r} already exists at {final_dir}")

    errata_dir.mkdir(parents=True, exist_ok=True)
    staging_dir = errata_dir / f".{run_id}.staging-{uuid.uuid4().hex}"
    staging_dir.mkdir(parents=True, exist_ok=False)

    try:
        (staging_dir / "ERRATUM.md").write_text(erratum_markdown, encoding="utf-8", newline="\n")
        provenance_json = json.dumps(provenance.model_dump(mode="json"), indent=2, ensure_ascii=False, sort_keys=True) + "\n"
        json.loads(provenance_json)  # validate round-trip before writing
        (staging_dir / "provenance.json").write_text(provenance_json, encoding="utf-8", newline="\n")
        (staging_dir / "failure-analysis.md").write_text(failure_analysis_markdown, encoding="utf-8", newline="\n")

        _validate_staged_erratum(staging_dir, expected_run_id=run_id)
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    try:
        os.rename(staging_dir, final_dir)
    except FileExistsError as error:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise ErratumAlreadyExistsError(f"erratum for {run_id!r} already exists at {final_dir}") from error
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    return {
        "erratum": final_dir / "ERRATUM.md",
        "provenance": final_dir / "provenance.json",
        "failure_analysis": final_dir / "failure-analysis.md",
    }


def _validate_staged_erratum(staging_dir: Path, *, expected_run_id: str) -> None:
    actual_names = {p.name for p in staging_dir.iterdir()}
    if actual_names != _EXPECTED_ERRATUM_FILES:
        raise ErratumValidationError(f"staging directory contains {sorted(actual_names)}, expected exactly {sorted(_EXPECTED_ERRATUM_FILES)}")

    try:
        raw_provenance = json.loads((staging_dir / "provenance.json").read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ErratumValidationError(f"provenance.json is not valid JSON: {error}") from error

    from pydantic import ValidationError

    try:
        parsed = BaselineProvenance(**raw_provenance)
    except ValidationError as error:
        raise ErratumValidationError(f"provenance.json failed BaselineProvenance validation: {error}") from error

    if parsed.evaluation_run_id != expected_run_id:
        raise ErratumValidationError(f"provenance.json evaluation_run_id {parsed.evaluation_run_id!r} does not match expected {expected_run_id!r}")

    for name in ("ERRATUM.md", "failure-analysis.md"):
        if not (staging_dir / name).read_text(encoding="utf-8").strip():
            raise ErratumValidationError(f"{name} must be non-empty text")
