"""M7.4 final correctness closure, Item 2 + Item 4: asserts the real,
already-written `comparison_errata/argus-e2e-causal-comparison-v1-live-run-1/`
addendum says what it must say, and that the frozen comparison bundle and
baseline it must never touch are unchanged. No live provider call anywhere
in this file.
"""

import hashlib
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
ADDENDUM_DIR = REPO_ROOT / "backend" / "evaluations" / "comparison_errata" / "argus-e2e-causal-comparison-v1-live-run-1"
COMPARISON_DIR = REPO_ROOT / "backend" / "evaluations" / "comparisons" / "argus-e2e-causal-comparison-v1-live-run-1"

pytestmark = pytest.mark.skipif(not ADDENDUM_DIR.is_dir(), reason="comparison integrity addendum not present in this checkout")


def test_addendum_directory_has_exactly_the_expected_three_files():
    assert {p.name for p in ADDENDUM_DIR.iterdir()} == {"INTEGRITY.md", "integrity-manifest.json", "grounded-metrics.json"}


def test_integrity_md_states_no_frozen_artifact_was_modified():
    text = (ADDENDUM_DIR / "INTEGRITY.md").read_text(encoding="utf-8")
    assert "does not modify, regenerate, rewrite, reorder, normalize, or replace" in text
    assert "No incident was rerun" in text


def test_integrity_md_reports_the_corrected_structured_metrics():
    text = (ADDENDUM_DIR / "INTEGRITY.md").read_text(encoding="utf-8")
    assert "Semantic Structured Hit@1:** 9 / 24 = 37.50%" in text
    assert "Grounded Structured Hit@1:** 8 / 24 = 33.33%" in text
    assert "Grounding-invalid incident(s):** INC-020" in text


def test_integrity_md_preserves_inc_020_as_semantically_correct():
    text = (ADDENDUM_DIR / "INTEGRITY.md").read_text(encoding="utf-8")
    assert "semantically_correct=true" in text
    assert "grounding_valid=false" in text
    assert "grounded_correct=false" in text


def test_integrity_md_documents_evidence_id_versions():
    text = (ADDENDUM_DIR / "INTEGRITY.md").read_text(encoding="utf-8")
    assert "incident_local_by_membership" in text or "incident-local by membership" in text
    assert "incident:<incident_id>:tool:<tool_name>:obs-<n>" in text


def test_integrity_md_documents_latency_regression_without_single_factor_causation():
    text = (ADDENDUM_DIR / "INTEGRITY.md").read_text(encoding="utf-8")
    assert "threefold" in text
    assert "does not establish that structured causal generation alone caused" in text
    assert "M8 or a later dedicated performance milestone" in text


def test_integrity_md_documents_retrospective_proof_limits():
    text = (ADDENDUM_DIR / "INTEGRITY.md").read_text(encoding="utf-8")
    assert "cannot independently prove that the file was never altered" in text


def test_integrity_manifest_parses_and_hashes_match_real_files():
    manifest = json.loads((ADDENDUM_DIR / "integrity-manifest.json").read_text(encoding="utf-8"))
    assert manifest["comparison_run_id"] == "argus-e2e-causal-comparison-v1-live-run-1"
    assert manifest["historical_records_modified"] is False
    for entry in manifest["artifact_hashes"]:
        actual = hashlib.sha256((COMPARISON_DIR / entry["name"]).read_bytes()).hexdigest()
        assert actual == entry["sha256"], f"{entry['name']} hash mismatch"


def test_grounded_metrics_sidecar_matches_integrity_md():
    grounded = json.loads((ADDENDUM_DIR / "grounded-metrics.json").read_text(encoding="utf-8"))
    assert grounded["semantic_structured_numerator"] == 9
    assert grounded["semantic_structured_denominator"] == 24
    assert grounded["grounded_structured_numerator"] == 8
    assert grounded["grounding_invalid_incident_ids"] == ["INC-020"]
    assert grounded["historical_records_modified"] is False


def test_frozen_comparison_bundle_unchanged_since_addendum_creation():
    manifest = json.loads((ADDENDUM_DIR / "integrity-manifest.json").read_text(encoding="utf-8"))
    for entry in manifest["artifact_hashes"]:
        path = COMPARISON_DIR / entry["name"]
        assert path.is_file()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
