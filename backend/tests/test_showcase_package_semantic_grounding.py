"""M10.6 Phase C: the M9.7 semantic-grounding evaluation artifacts (the Lab's
Grounding tab's `showcase/semantic-grounding/*.json` dependency) must be
produced by the real builder and included in the manifest's hash inventory,
not merely present on disk out of band. Mirrors test_showcase_package.py's
coverage style for this one additive section.
"""

import hashlib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SHOWCASE_ROOT = REPO_ROOT / "showcase"
SEMANTIC_GROUNDING_RUNS_DIR = REPO_ROOT / "backend" / "evaluations" / "semantic_grounding" / "runs"

REQUIRED_FILES = {
    "eval-summary.json": SEMANTIC_GROUNDING_RUNS_DIR / "semantic-grounding-eval-v1" / "summary.json",
    "real-inc-001-falsification.json": SEMANTIC_GROUNDING_RUNS_DIR / "real-inc-001-falsification-v1" / "report.json",
    "real-inc-005-falsification.json": SEMANTIC_GROUNDING_RUNS_DIR / "real-inc-005-falsification-v1" / "report.json",
}


def test_semantic_grounding_section_files_exist():
    for name in REQUIRED_FILES:
        assert (SHOWCASE_ROOT / "semantic-grounding" / name).is_file(), f"missing semantic-grounding/{name}"


def test_semantic_grounding_section_content_matches_real_accepted_source():
    """The package copy must be a verbatim (re-serialized, never edited)
    reflection of the real M9.7 evaluation output; never hand-authored or
    silently diverged from the accepted source artifact."""
    for name, source_path in REQUIRED_FILES.items():
        package_data = json.loads((SHOWCASE_ROOT / "semantic-grounding" / name).read_text(encoding="utf-8"))
        source_data = json.loads(source_path.read_text(encoding="utf-8"))
        assert package_data == source_data, f"semantic-grounding/{name} diverges from its real accepted source"


def test_manifest_includes_all_three_semantic_grounding_files_with_valid_hashes():
    manifest = json.loads((SHOWCASE_ROOT / "manifest.json").read_text(encoding="utf-8"))
    manifest_paths = {entry["path"] for entry in manifest["package_files"]}
    for name in REQUIRED_FILES:
        rel_path = f"semantic-grounding/{name}"
        assert rel_path in manifest_paths, f"{rel_path} missing from manifest.json's package_files"

    entries_by_path = {entry["path"]: entry for entry in manifest["package_files"]}
    for name in REQUIRED_FILES:
        rel_path = f"semantic-grounding/{name}"
        entry = entries_by_path[rel_path]
        actual_hash = hashlib.sha256((SHOWCASE_ROOT / rel_path).read_bytes()).hexdigest()
        assert actual_hash == entry["sha256"], f"hash mismatch for {rel_path}"


def test_no_unexpected_semantic_grounding_files_silently_accepted():
    """Every file actually on disk under semantic-grounding/ must be one of
    the three required, known artifacts; an unexpected extra file is a
    build defect (something copied the folder by hand again), not silently
    tolerated."""
    on_disk = {p.name for p in (SHOWCASE_ROOT / "semantic-grounding").glob("*.json")}
    assert on_disk == set(REQUIRED_FILES.keys())
