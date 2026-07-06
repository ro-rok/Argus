"""M7 final integrity closure, Fix 1: frozen-source enforcement for future
immutable live runs.

Every git call is dependency-injected (`git_status_fn`/`git_ls_files_fn`/
`git_rev_parse_fn`) so these tests are fully deterministic and never depend on
this repository's actual working-tree state at test time. No live provider or
infrastructure call anywhere in this file.
"""

import json

import pytest

from evaluations.source_manifest import (
    DirtyTreeError,
    SourceManifest,
    SourceManifestMismatchError,
    UntrackedFileError,
    capture_and_require_frozen_source,
    compute_source_manifest,
    require_clean_and_tracked,
    require_frozen_source,
)


def _clean_status(_repo_root):
    return ""


def _clean_ls_files(load_bearing_relpaths):
    def _fn(_repo_root):
        return "\n".join(load_bearing_relpaths) + "\n"
    return _fn


def _rev_parse(sha: str):
    return lambda _repo_root: sha


@pytest.fixture
def load_bearing_files(tmp_path):
    repo_root = tmp_path / "repo"
    a = repo_root / "evaluations" / "live_runner.py"
    b = repo_root / "app" / "agent" / "nodes.py"
    a.parent.mkdir(parents=True, exist_ok=True)
    b.parent.mkdir(parents=True, exist_ok=True)
    a.write_text("print('a')\n", encoding="utf-8")
    b.write_text("print('b')\n", encoding="utf-8")
    return repo_root, [a, b], ["evaluations/live_runner.py", "app/agent/nodes.py"]


def test_require_clean_and_tracked_passes_when_clean_and_tracked(load_bearing_files):
    repo_root, paths, relpaths = load_bearing_files
    require_clean_and_tracked(paths, repo_root=repo_root, git_status_fn=_clean_status, git_ls_files_fn=_clean_ls_files(relpaths))


def test_require_clean_and_tracked_rejects_dirty_file(load_bearing_files):
    repo_root, paths, relpaths = load_bearing_files

    def dirty_status(_repo_root):
        return " M evaluations/live_runner.py\n"

    with pytest.raises(DirtyTreeError, match="live_runner.py"):
        require_clean_and_tracked(paths, repo_root=repo_root, git_status_fn=dirty_status, git_ls_files_fn=_clean_ls_files(relpaths))


def test_require_clean_and_tracked_rejects_untracked_file(load_bearing_files):
    repo_root, paths, relpaths = load_bearing_files

    def untracked_status(_repo_root):
        return "?? app/agent/nodes.py\n"

    with pytest.raises(UntrackedFileError, match="nodes.py"):
        require_clean_and_tracked(paths, repo_root=repo_root, git_status_fn=untracked_status, git_ls_files_fn=_clean_ls_files(relpaths))


def test_require_clean_and_tracked_rejects_file_missing_from_ls_files(load_bearing_files):
    repo_root, paths, relpaths = load_bearing_files
    with pytest.raises(UntrackedFileError):
        require_clean_and_tracked(paths, repo_root=repo_root, git_status_fn=_clean_status, git_ls_files_fn=_clean_ls_files(relpaths[:1]))


def test_compute_source_manifest_hashes_every_file_and_records_git_sha(load_bearing_files):
    repo_root, paths, _relpaths = load_bearing_files
    manifest = compute_source_manifest(paths, repo_root=repo_root, git_rev_parse_fn=_rev_parse("deadbeef"))
    assert manifest.git_sha == "deadbeef"
    assert len(manifest.file_hashes) == 2
    assert manifest.all_tracked is True


def test_compute_source_manifest_rejects_missing_file(tmp_path):
    missing = tmp_path / "does_not_exist.py"
    with pytest.raises(UntrackedFileError):
        compute_source_manifest([missing], repo_root=tmp_path, git_rev_parse_fn=_rev_parse("deadbeef"))


def test_require_frozen_source_establishes_canonical_on_first_call(tmp_path, load_bearing_files):
    repo_root, paths, _relpaths = load_bearing_files
    progress_dir = tmp_path / ".run.progress"
    current = compute_source_manifest(paths, repo_root=repo_root, git_rev_parse_fn=_rev_parse("sha-1"))

    result = require_frozen_source(progress_dir, current)
    assert result.git_sha == "sha-1"
    assert (progress_dir / "source_manifest.json").exists()


def test_require_frozen_source_resume_with_identical_manifest_passes(tmp_path, load_bearing_files):
    repo_root, paths, _relpaths = load_bearing_files
    progress_dir = tmp_path / ".run.progress"
    current = compute_source_manifest(paths, repo_root=repo_root, git_rev_parse_fn=_rev_parse("sha-1"))
    require_frozen_source(progress_dir, current)

    # A second invocation recomputing the exact same manifest must pass.
    second = compute_source_manifest(paths, repo_root=repo_root, git_rev_parse_fn=_rev_parse("sha-1"))
    result = require_frozen_source(progress_dir, second)
    assert result.git_sha == "sha-1"


def test_require_frozen_source_resume_with_different_sha_fails(tmp_path, load_bearing_files):
    repo_root, paths, _relpaths = load_bearing_files
    progress_dir = tmp_path / ".run.progress"
    require_frozen_source(progress_dir, compute_source_manifest(paths, repo_root=repo_root, git_rev_parse_fn=_rev_parse("sha-1")))

    second = compute_source_manifest(paths, repo_root=repo_root, git_rev_parse_fn=_rev_parse("sha-2"))
    with pytest.raises(SourceManifestMismatchError):
        require_frozen_source(progress_dir, second)


def test_require_frozen_source_resume_after_file_content_change_fails(tmp_path, load_bearing_files):
    repo_root, paths, _relpaths = load_bearing_files
    progress_dir = tmp_path / ".run.progress"
    require_frozen_source(progress_dir, compute_source_manifest(paths, repo_root=repo_root, git_rev_parse_fn=_rev_parse("sha-1")))

    paths[0].write_text("print('mutated')\n", encoding="utf-8")
    second = compute_source_manifest(paths, repo_root=repo_root, git_rev_parse_fn=_rev_parse("sha-1"))
    with pytest.raises(SourceManifestMismatchError):
        require_frozen_source(progress_dir, second)


def test_require_frozen_source_never_overwrites_canonical_on_mismatch(tmp_path, load_bearing_files):
    repo_root, paths, _relpaths = load_bearing_files
    progress_dir = tmp_path / ".run.progress"
    require_frozen_source(progress_dir, compute_source_manifest(paths, repo_root=repo_root, git_rev_parse_fn=_rev_parse("sha-1")))
    before = json.loads((progress_dir / "source_manifest.json").read_text(encoding="utf-8"))

    mismatched = compute_source_manifest(paths, repo_root=repo_root, git_rev_parse_fn=_rev_parse("sha-DIFFERENT"))
    with pytest.raises(SourceManifestMismatchError):
        require_frozen_source(progress_dir, mismatched)

    after = json.loads((progress_dir / "source_manifest.json").read_text(encoding="utf-8"))
    assert before == after
    assert after["git_sha"] == "sha-1"


def test_capture_and_require_frozen_source_end_to_end(tmp_path, load_bearing_files):
    repo_root, paths, relpaths = load_bearing_files
    progress_dir = tmp_path / ".run.progress"

    result = capture_and_require_frozen_source(
        progress_dir, load_bearing_paths=paths, repo_root=repo_root,
        git_status_fn=_clean_status, git_ls_files_fn=_clean_ls_files(relpaths), git_rev_parse_fn=_rev_parse("sha-1"),
    )
    assert result.git_sha == "sha-1"

    # Resume: dirty tree must block before the manifest is even recomputed.
    def dirty_status(_repo_root):
        return " M evaluations/live_runner.py\n"

    with pytest.raises(DirtyTreeError):
        capture_and_require_frozen_source(
            progress_dir, load_bearing_paths=paths, repo_root=repo_root,
            git_status_fn=dirty_status, git_ls_files_fn=_clean_ls_files(relpaths), git_rev_parse_fn=_rev_parse("sha-1"),
        )


class TestSourceManifestStrictSchema:
    def test_forbids_unknown_fields(self):
        base = SourceManifest(git_sha="a", file_hashes=[], all_tracked=True).model_dump(mode="python")
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SourceManifest(**{**base, "unexpected": "oops"})
