"""M7 final integrity closure, Fix 1 (future-run requirement): before any new
*immutable* live benchmark run starts, require a clean, fully-tracked git tree
for every load-bearing production/evaluation source file, record the exact Git
SHA and per-file content hash of each one, and persist that source manifest
once per `evaluation_run_id` so every subsequent resumed invocation is checked
against the exact same frozen source -- never re-derived, never "recovered
later".

This closes the gap the `argus-e2e-baseline-v1-live-run-1-provenance-clarification`
erratum documents: `ARGUS_E2E_BASELINE_V1` itself was produced from uncommitted
working-tree files whose exact bytes were never preserved. This module cannot
retroactively fix that -- it only prevents the same gap from recurring on any
future run that opts in via `capture_and_require_frozen_source()`.

Dependency-injectable git calls (`git_status_fn`/`git_ls_files_fn`/
`git_rev_parse_fn`), mirroring `evaluations.live_runner.RunLock`'s injectable
`pid_is_alive` -- lets tests exercise dirty/untracked/clean scenarios
deterministically without depending on this repository's real working-tree
state at test time.
"""

import json
import os
import subprocess
from pathlib import Path

from evaluations.errata import FileHash, hash_files
from evaluations.metric_schemas import StrictEvaluationModel


class DirtyTreeError(Exception):
    """Raised when a load-bearing path has uncommitted modifications."""


class UntrackedFileError(Exception):
    """Raised when a load-bearing path is untracked by git, or does not exist."""


class SourceManifestMismatchError(Exception):
    """Raised when a resumed invocation's freshly-captured source manifest
    disagrees with the canonical manifest already persisted for this run.
    Never overwrites the canonical manifest -- this is a hard block."""


class SourceManifest(StrictEvaluationModel):
    git_sha: str
    file_hashes: list[FileHash]
    all_tracked: bool


def _run_git(repo_root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=str(repo_root), capture_output=True, text=True, timeout=10, check=False)
    return result.stdout if result.returncode == 0 else ""


def _default_git_status(repo_root: Path) -> str:
    return _run_git(repo_root, "status", "--porcelain")


def _default_git_ls_files(repo_root: Path) -> str:
    return _run_git(repo_root, "ls-files")


def _default_git_rev_parse(repo_root: Path) -> str:
    return _run_git(repo_root, "rev-parse", "HEAD").strip()


def _relpath(path: Path, repo_root: Path) -> str:
    try:
        return str(path.resolve().relative_to(repo_root.resolve())).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def require_clean_and_tracked(
    load_bearing_paths: list[Path],
    *,
    repo_root: Path,
    git_status_fn=_default_git_status,
    git_ls_files_fn=_default_git_ls_files,
) -> None:
    """Raises `DirtyTreeError`/`UntrackedFileError` if any load-bearing path is
    dirty (modified, staged, or untracked in git status) or not tracked at
    all. Called before a single incident executes."""
    status_lines = [line for line in git_status_fn(repo_root).splitlines() if line.strip()]
    dirty_relpaths = {line[3:] for line in status_lines if not line.startswith("??")}
    untracked_relpaths = {line[3:] for line in status_lines if line.startswith("??")}
    tracked_relpaths = {line.strip() for line in git_ls_files_fn(repo_root).splitlines() if line.strip()}

    relpaths = [_relpath(p, repo_root) for p in load_bearing_paths]

    dirty_hits = sorted(r for r in relpaths if r in dirty_relpaths)
    if dirty_hits:
        raise DirtyTreeError(f"Refusing to start an immutable run: load-bearing file(s) are dirty in the working tree: {dirty_hits}")

    untracked_hits = sorted(r for r in relpaths if r in untracked_relpaths or r not in tracked_relpaths)
    if untracked_hits:
        raise UntrackedFileError(f"Refusing to start an immutable run: load-bearing file(s) are untracked by git: {untracked_hits}")


def compute_source_manifest(
    load_bearing_paths: list[Path], *, repo_root: Path, git_rev_parse_fn=_default_git_rev_parse
) -> SourceManifest:
    """Hashes every load-bearing path (raises if any is missing -- a missing
    load-bearing file can never silently produce a valid manifest) and records
    the current Git SHA."""
    missing = [str(p) for p in load_bearing_paths if not p.is_file()]
    if missing:
        raise UntrackedFileError(f"Refusing to start an immutable run: load-bearing file(s) do not exist: {sorted(missing)}")
    file_hashes: list[FileHash] = hash_files(load_bearing_paths)
    return SourceManifest(git_sha=git_rev_parse_fn(repo_root), file_hashes=file_hashes, all_tracked=True)


def _manifest_path(progress_dir: Path) -> Path:
    return progress_dir / "source_manifest.json"


def _atomic_write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def require_frozen_source(progress_dir: Path, current: SourceManifest) -> SourceManifest:
    """Capture-once / require-exact-match-forever, mirroring
    `evaluations.corpus.require_canonical_corpus_snapshot()`'s idiom. The
    persisted manifest is never overwritten once it exists -- a mismatch
    raises `SourceManifestMismatchError` instead."""
    path = _manifest_path(progress_dir)
    if not path.exists():
        _atomic_write_json(path, current.model_dump(mode="json"))
        return current
    canonical = SourceManifest(**json.loads(path.read_text(encoding="utf-8")))
    if canonical.model_dump(mode="json") != current.model_dump(mode="json"):
        raise SourceManifestMismatchError(
            f"Refusing to continue: this invocation's source manifest disagrees with the canonical manifest "
            f"already persisted for this run at {path} (canonical git_sha={canonical.git_sha!r}, "
            f"current git_sha={current.git_sha!r})."
        )
    return canonical


def capture_and_require_frozen_source(
    progress_dir: Path,
    *,
    load_bearing_paths: list[Path],
    repo_root: Path,
    git_status_fn=_default_git_status,
    git_ls_files_fn=_default_git_ls_files,
    git_rev_parse_fn=_default_git_rev_parse,
) -> SourceManifest:
    """The single entry point `live_runner.run_benchmark(enforce_frozen_source=True)`
    calls on every invocation, including the first: reject a dirty/untracked
    tree, then capture-once/require-match-forever the frozen source manifest
    for this run's `progress_dir`."""
    require_clean_and_tracked(load_bearing_paths, repo_root=repo_root, git_status_fn=git_status_fn, git_ls_files_fn=git_ls_files_fn)
    current = compute_source_manifest(load_bearing_paths, repo_root=repo_root, git_rev_parse_fn=git_rev_parse_fn)
    return require_frozen_source(progress_dir, current)
