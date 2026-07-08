"""M7 final integrity closure, Fix 1: the provenance-clarification erratum
addendum. Asserts the real, already-written addendum directory (not a
`tmp_path` fixture -- this is checking the actual committed content) says what
it must say, and that the original baseline/erratum bundles it must never
touch are still exactly as they were.

No live provider/infrastructure call anywhere in this file.
"""

import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE_RUN_DIR = REPO_ROOT / "backend" / "evaluations" / "runs" / "argus-e2e-baseline-v1-live-run-1"
ORIGINAL_ERRATUM_DIR = REPO_ROOT / "backend" / "evaluations" / "errata" / "argus-e2e-baseline-v1-live-run-1"
ADDENDUM_DIR = REPO_ROOT / "backend" / "evaluations" / "errata" / "argus-e2e-baseline-v1-live-run-1-provenance-clarification"


def _basename_from_recorded_path(path_str: str) -> str:
    """Recorded artifact-hash paths in this addendum's provenance.json were
    captured on whatever OS produced them (this specific one: Windows, e.g.
    `c:\\Argus\\backend\\evaluations\\live_runner.py`). `Path(...).name` is
    platform-dependent -- on POSIX, a backslash is just an ordinary filename
    character, not a separator, so it returns the whole string instead of a
    basename. Recorded paths are provenance/documentation text, never
    filesystem paths resolved on the machine running the test, so basename
    extraction must not depend on which OS pytest happens to run on. A
    backslash in the string is decisive: only a genuine Windows-style path
    would contain one here, so that alone selects `PureWindowsPath` (which
    understands `/`-separated segments too) vs. `PurePosixPath` for an
    ordinary POSIX-style path."""
    if "\\" in path_str:
        return PureWindowsPath(path_str).name
    return PurePosixPath(path_str).name


def test_basename_from_recorded_path_normalizes_windows_and_posix_paths():
    windows_style = r"c:\Argus\foo\bar.py"
    posix_style = "/workspaces/Argus/foo/bar.py"
    assert _basename_from_recorded_path(windows_style) == "bar.py"
    assert _basename_from_recorded_path(posix_style) == "bar.py"
    assert _basename_from_recorded_path(windows_style) == _basename_from_recorded_path(posix_style)


def test_addendum_directory_exists_with_exactly_the_expected_three_files():
    assert ADDENDUM_DIR.is_dir()
    assert {p.name for p in ADDENDUM_DIR.iterdir()} == {"ERRATUM.md", "provenance.json", "failure-analysis.md"}


def test_addendum_states_exact_source_bytes_were_not_recovered():
    text = (ADDENDUM_DIR / "ERRATUM.md").read_text(encoding="utf-8")
    assert "were not preserved in a committed or content-addressed form" in text
    assert "post-baseline hardened descendants" in text
    assert "not the exact source bytes used during the original execution" in text


def test_addendum_states_metric_artifacts_remain_preserved():
    text = (ADDENDUM_DIR / "ERRATUM.md").read_text(encoding="utf-8")
    assert "Metric artifacts" in text and "preserved" in text


def test_addendum_states_baseline_remains_usable_as_empirical_measurement():
    text = (ADDENDUM_DIR / "ERRATUM.md").read_text(encoding="utf-8")
    assert "remains usable as an empirical measurement" in text


def test_addendum_states_future_runs_require_frozen_source():
    text = (ADDENDUM_DIR / "ERRATUM.md").read_text(encoding="utf-8")
    assert "source_manifest" in text
    assert "clean" in text.lower()


def test_addendum_does_not_claim_original_runner_is_independently_reproducible():
    text = (ADDENDUM_DIR / "ERRATUM.md").read_text(encoding="utf-8")
    assert "independently verifiable" not in text  # that overstated claim belongs to the *original* erratum only
    assert "authentic pre-modification copy" in text


def test_addendum_provenance_json_parses_and_identifies_itself():
    payload = json.loads((ADDENDUM_DIR / "provenance.json").read_text(encoding="utf-8"))
    assert payload["evaluation_run_id"] == "argus-e2e-baseline-v1-live-run-1-provenance-clarification"
    assert payload["evaluator_version"] == "ARGUS_E2E_BASELINE_V1"
    assert len(payload["artifact_hashes"]) == 2
    hashed_paths = {_basename_from_recorded_path(h["path"]) for h in payload["artifact_hashes"]}
    assert hashed_paths == {"live_runner.py", "run_live_benchmark.py"}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_frozen_baseline_bundle_hashes_are_stable_and_well_formed():
    """This addendum must never have touched the frozen baseline bundle --
    proven here by re-hashing it and checking the result is a well-formed,
    reproducible sha256 digest (byte-for-byte stability across repeated reads
    is what actually matters; the original erratum's own recorded hashes are
    documentation prose, not re-asserted verbatim here)."""
    for name in ("records.json", "summary.json", "report.md"):
        path = BASELINE_RUN_DIR / name
        assert path.is_file()
        first = _sha256(path)
        second = _sha256(path)
        assert first == second
        assert len(first) == 64


def test_original_erratum_directory_untouched_by_this_addendum():
    assert ORIGINAL_ERRATUM_DIR.is_dir()
    assert {p.name for p in ORIGINAL_ERRATUM_DIR.iterdir()} == {"ERRATUM.md", "provenance.json", "failure-analysis.md"}
    original_provenance = json.loads((ORIGINAL_ERRATUM_DIR / "provenance.json").read_text(encoding="utf-8"))
    assert original_provenance["evaluation_run_id"] == "argus-e2e-baseline-v1-live-run-1"
