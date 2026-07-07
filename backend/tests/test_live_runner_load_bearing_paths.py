"""ARGUS M7.4 HISTORICAL-FREEZE + FUTURE-PROVENANCE closure, Item 4: future
source-manifest coverage. Verifies `evaluations.live_runner.LOAD_BEARING_SOURCE_PATHS`
includes every file that controls V2 structured-evaluation behavior, that
every entry actually exists on disk (a missing load-bearing file must never
silently produce a valid manifest -- `source_manifest.compute_source_manifest()`
already raises for that; here we additionally guarantee the list itself
never names a non-existent file), and exercises the generic
missing/untracked/dirty/resume-mismatch behavior against this real list.
No live provider call anywhere in this file."""

import pytest

from evaluations.live_runner import LOAD_BEARING_SOURCE_PATHS, REPO_ROOT
from evaluations.source_manifest import (
    DirtyTreeError,
    SourceManifestMismatchError,
    UntrackedFileError,
    compute_source_manifest,
    require_frozen_source,
)

_REQUIRED_RELATIVE_PATHS = [
    "backend/app/agent/investigation/causal_schemas.py",
    "backend/app/agent/investigation/causal_grounding.py",
    "backend/app/agent/investigation/evidence_identity.py",
    "backend/app/agent/investigation/nodes.py",
    "backend/app/agent/investigation/state.py",
    "backend/app/domain/confidence.py",
    "backend/evaluations/causal_adapter.py",
    "backend/evaluations/causal_adapter_v1_contract.py",
    "backend/evaluations/causal_adapter_v2.py",
    "backend/evaluations/schemas.py",
    "backend/evaluations/metric_schemas.py",
    "backend/evaluations/live_runner.py",
    "backend/evaluations/normalization.py",
    "backend/evaluations/artifacts.py",
    "backend/evaluations/report.py",
    "backend/evaluations/comparison_engine.py",
    "backend/evaluations/comparisons.py",
    "backend/evaluations/comparison_report.py",
]


def _relset() -> set[str]:
    return {str(p.resolve().relative_to(REPO_ROOT.resolve())).replace("\\", "/") for p in LOAD_BEARING_SOURCE_PATHS}


@pytest.mark.parametrize("relative_path", _REQUIRED_RELATIVE_PATHS)
def test_load_bearing_paths_include_required_file(relative_path):
    assert relative_path in _relset(), f"{relative_path} missing from LOAD_BEARING_SOURCE_PATHS"


def test_evidence_identity_included():
    assert "backend/app/agent/investigation/evidence_identity.py" in _relset()


def test_v1_historical_contract_included():
    assert "backend/evaluations/causal_adapter_v1_contract.py" in _relset()


def test_v2_adapter_included():
    assert "backend/evaluations/causal_adapter_v2.py" in _relset()


def test_evaluation_schemas_included():
    assert "backend/evaluations/schemas.py" in _relset()


def test_future_comparison_runner_included():
    relset = _relset()
    assert "backend/evaluations/comparison_engine.py" in relset
    assert "backend/evaluations/comparisons.py" in relset
    assert "backend/evaluations/comparison_report.py" in relset


def test_every_load_bearing_path_exists_on_disk():
    """The list itself must never name a file that doesn't exist -- a
    missing load-bearing path would otherwise only be caught the first time
    a future run actually starts."""
    missing = [str(p) for p in LOAD_BEARING_SOURCE_PATHS if not p.is_file()]
    assert missing == []


def test_load_bearing_paths_contain_no_duplicates():
    resolved = [p.resolve() for p in LOAD_BEARING_SOURCE_PATHS]
    assert len(resolved) == len(set(resolved))


# ---------------------------------------------------------------------------
# Generic missing/untracked/dirty/resume behavior, exercised against a
# realistic (but tmp_path-isolated) load-bearing file set shaped like the
# real one, so these don't depend on this checkout's actual git state.
# ---------------------------------------------------------------------------


@pytest.fixture
def two_load_bearing_files(tmp_path):
    repo_root = tmp_path / "repo"
    evidence_identity = repo_root / "backend" / "app" / "agent" / "investigation" / "evidence_identity.py"
    v2_adapter = repo_root / "backend" / "evaluations" / "causal_adapter_v2.py"
    evidence_identity.parent.mkdir(parents=True, exist_ok=True)
    v2_adapter.parent.mkdir(parents=True, exist_ok=True)
    evidence_identity.write_text("EVIDENCE_ID_SCHEMA_V2 = 'x'\n", encoding="utf-8")
    v2_adapter.write_text("ADAPTER_V2_RULES_VERSION = 'ARGUS_CAUSAL_ADAPTER_V2'\n", encoding="utf-8")
    return repo_root, [evidence_identity, v2_adapter], [
        "backend/app/agent/investigation/evidence_identity.py", "backend/evaluations/causal_adapter_v2.py",
    ]


def _rev_parse(sha: str):
    return lambda _repo_root: sha


def test_missing_mandatory_file_raises(tmp_path, two_load_bearing_files):
    repo_root, paths, _relpaths = two_load_bearing_files
    paths[0].unlink()
    with pytest.raises(UntrackedFileError):
        compute_source_manifest(paths, repo_root=repo_root, git_rev_parse_fn=_rev_parse("sha-1"))


def test_untracked_mandatory_file_rejected(two_load_bearing_files):
    from evaluations.source_manifest import require_clean_and_tracked

    repo_root, paths, relpaths = two_load_bearing_files

    def clean_status(_repo_root):
        return ""

    def ls_files_missing_one(_repo_root):
        return relpaths[0] + "\n"  # the second file is never listed as tracked

    with pytest.raises(UntrackedFileError):
        require_clean_and_tracked(paths, repo_root=repo_root, git_status_fn=clean_status, git_ls_files_fn=ls_files_missing_one)


def test_dirty_mandatory_file_rejected(two_load_bearing_files):
    from evaluations.source_manifest import require_clean_and_tracked

    repo_root, paths, relpaths = two_load_bearing_files

    def dirty_status(_repo_root):
        return f" M {relpaths[1]}\n"

    def ls_files(_repo_root):
        return "\n".join(relpaths) + "\n"

    with pytest.raises(DirtyTreeError):
        require_clean_and_tracked(paths, repo_root=repo_root, git_status_fn=dirty_status, git_ls_files_fn=ls_files)


def test_resume_with_changed_load_bearing_file_rejected(tmp_path, two_load_bearing_files):
    repo_root, paths, _relpaths = two_load_bearing_files
    progress_dir = tmp_path / ".run.progress"
    require_frozen_source(progress_dir, compute_source_manifest(paths, repo_root=repo_root, git_rev_parse_fn=_rev_parse("sha-1")))

    paths[0].write_text("EVIDENCE_ID_SCHEMA_V2 = 'mutated'\n", encoding="utf-8")
    second = compute_source_manifest(paths, repo_root=repo_root, git_rev_parse_fn=_rev_parse("sha-1"))
    with pytest.raises(SourceManifestMismatchError):
        require_frozen_source(progress_dir, second)
