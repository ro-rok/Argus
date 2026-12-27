"""M9.4: showcase package builder/validator tests."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SHOWCASE_ROOT = REPO_ROOT / "showcase"


def _load_module(name: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / rel_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_showcase_package_exists():
    assert SHOWCASE_ROOT.is_dir(), "run backend/scripts/build_showcase_package.py first"
    assert (SHOWCASE_ROOT / "manifest.json").is_file()
    assert (SHOWCASE_ROOT / "build_metadata.json").is_file()
    assert (SHOWCASE_ROOT / "limitations.json").is_file()


def test_all_three_incident_directories_have_required_files():
    for incident_id in ("REAL-INC-001", "REAL-INC-002", "REAL-INC-003"):
        incident_dir = SHOWCASE_ROOT / "incidents" / incident_id
        for name in ("replay.json", "summary.json", "evidence.json", "forensic.json"):
            assert (incident_dir / name).is_file(), f"missing {incident_id}/{name}"


def test_retrieval_and_comparisons_sections_exist():
    for name in ("corpus_manifest.json", "retrieval_examples.json", "phase_b_seed_manifest.json"):
        assert (SHOWCASE_ROOT / "retrieval" / name).is_file()
    for name in ("real_inc_001_002_003_evolution.json", "model_comparison_by_incident.json"):
        assert (SHOWCASE_ROOT / "comparisons" / name).is_file()


def test_model_validation_section_is_present_or_cleanly_skipped():
    """A skipped placeholder has status="skipped"; real M9.3 content has
    either a shadow_label (model rows) or a showcase_label (embedding
    rows) instead -- either shape is a valid, non-crashing outcome."""
    for name in ("results.json", "summary.json", "embedding_results.json", "embedding_summary.json"):
        data = json.loads((SHOWCASE_ROOT / "model-validation" / name).read_text(encoding="utf-8"))
        is_skipped_placeholder = data.get("status") == "skipped"
        is_real_content = "shadow_label" in data or "showcase_label" in data
        assert is_skipped_placeholder or is_real_content, f"{name}: unrecognized shape {list(data.keys())}"


def test_manifest_hashes_match_disk_files():
    manifest = json.loads((SHOWCASE_ROOT / "manifest.json").read_text(encoding="utf-8"))
    import hashlib

    for entry in manifest["package_files"]:
        file_path = SHOWCASE_ROOT / entry["path"]
        assert file_path.is_file(), f"manifest references missing file {entry['path']}"
        actual = hashlib.sha256(file_path.read_bytes()).hexdigest()
        assert actual == entry["sha256"], f"hash mismatch for {entry['path']}"


def test_no_secrets_anywhere_in_package():
    scrub = _load_module("scrub_module", "backend/evaluations/replay/scrub.py")
    for path in SHOWCASE_ROOT.rglob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        violations = scrub.scan_value_for_secrets(data)
        assert not violations, f"{path.relative_to(SHOWCASE_ROOT)}: {violations}"


def test_evidence_ids_in_replay_resolve_in_evidence_appendix():
    for incident_id in ("REAL-INC-001", "REAL-INC-002", "REAL-INC-003"):
        incident_dir = SHOWCASE_ROOT / "incidents" / incident_id
        replay = json.loads((incident_dir / "replay.json").read_text(encoding="utf-8"))
        evidence = json.loads((incident_dir / "evidence.json").read_text(encoding="utf-8"))
        known_ids = {entry["evidence_id"] for entry in evidence["entries"]}
        for event in replay["timeline_events"]:
            for evidence_id in event["evidence_ids"]:
                assert evidence_id in known_ids
            for doc_id in event["retrieved_doc_ids"]:
                assert doc_id in known_ids


def test_content_bearing_files_are_deterministic_across_rebuilds(tmp_path):
    """A rebuild must reproduce the committed content-bearing JSON byte for
    byte; only build_metadata.json (wall-clock) and manifest.json (which embeds
    its hash) may legitimately change. It builds into a temporary copy so that
    running the tests never rewrites the committed package."""
    import hashlib

    def hashes(root):
        return {
            str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(root.rglob("*.json"))
        }

    output = tmp_path / "showcase"
    shutil.copytree(SHOWCASE_ROOT, output)
    subprocess.run(
        [sys.executable, str(REPO_ROOT / "backend" / "scripts" / "build_showcase_package.py")],
        cwd=REPO_ROOT,
        env={**os.environ, "ARGUS_SHOWCASE_OUTPUT": str(output)},
        check=True,
        capture_output=True,
    )
    before, after = hashes(SHOWCASE_ROOT), hashes(output)

    allowed_to_change = {"build_metadata.json", "manifest.json"}
    for path, before_hash in before.items():
        if path in allowed_to_change:
            continue
        assert after[path] == before_hash, f"{path} changed across a rebuild with no source changes"


def test_validator_script_passes():
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "backend" / "scripts" / "validate_showcase_package.py")],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PASS: showcase package validated offline." in result.stdout


def test_build_metadata_has_wall_clock_only_here():
    metadata = json.loads((SHOWCASE_ROOT / "build_metadata.json").read_text(encoding="utf-8"))
    assert "build_invoked_at" in metadata
    assert "generator_version" in metadata
