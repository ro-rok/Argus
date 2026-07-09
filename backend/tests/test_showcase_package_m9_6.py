"""M9.6: showcase package additions -- REAL-INC-004/005 incident
directories, the multi-scenario comparison, and the additive M9.6 model
shadow-comparison section. Mirrors test_showcase_package.py's coverage
style for the new additions only."""

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SHOWCASE_ROOT = REPO_ROOT / "showcase"


def test_new_incident_directories_have_required_files():
    for incident_id in ("REAL-INC-004", "REAL-INC-005"):
        incident_dir = SHOWCASE_ROOT / "incidents" / incident_id
        for name in ("replay.json", "summary.json", "evidence.json", "forensic.json"):
            assert (incident_dir / name).is_file(), f"missing {incident_id}/{name}"


def test_multi_scenario_comparison_exists_and_covers_three_fault_classes():
    path = SHOWCASE_ROOT / "comparisons" / "multi_scenario_real_incident_comparison.json"
    assert path.is_file()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["schema_version"] == "ARGUS_SHOWCASE_MULTI_SCENARIO_COMPARISON_V1"
    fault_classes = {entry["fault_class"] for entry in data["entries"]}
    assert fault_classes == {
        "hard_dependency_outage",
        "downstream_latency_timeout_degradation",
        "resource_pressure_saturation",
    }
    incident_ids = {entry["incident_id"] for entry in data["entries"]}
    assert incident_ids == {"REAL-INC-001", "REAL-INC-002", "REAL-INC-003", "REAL-INC-004", "REAL-INC-005"}


def test_original_three_evolution_comparison_still_scoped_to_chaos_001_only():
    """M9.6 must not fold the new incidents into the original, chaos-001-
    only evolution comparison -- that stays exactly as M9 left it."""
    path = SHOWCASE_ROOT / "comparisons" / "real_inc_001_002_003_evolution.json"
    assert path.is_file()
    data = json.loads(path.read_text(encoding="utf-8"))
    incident_ids = {entry["incident_id"] for entry in data["entries"]}
    assert incident_ids == {"REAL-INC-001", "REAL-INC-002", "REAL-INC-003"}


def test_m9_6_model_comparison_by_incident_present():
    path = SHOWCASE_ROOT / "comparisons" / "model_comparison_by_incident_m9_6.json"
    assert path.is_file()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data.get("status") != "skipped"
    assert set(data["comparisons"]) == {"REAL-INC-004", "REAL-INC-005"}


def test_m9_3_model_comparison_by_incident_unaffected():
    """M9.6's shadow round must never touch M9.3's own comparison file."""
    path = SHOWCASE_ROOT / "comparisons" / "model_comparison_by_incident.json"
    assert path.is_file()
    data = json.loads(path.read_text(encoding="utf-8"))
    if "comparisons" in data:
        assert "REAL-INC-004" not in data["comparisons"]
        assert "REAL-INC-005" not in data["comparisons"]


def test_m9_6_model_validation_shadow_section_present():
    for name in ("m9_6_shadow_results.json", "m9_6_shadow_summary.json"):
        path = SHOWCASE_ROOT / "model-validation" / name
        assert path.is_file()
        data = json.loads(path.read_text(encoding="utf-8"))
        assert "shadow_label" in data or data.get("status") == "skipped"


def test_manifest_includes_all_five_incidents():
    manifest = json.loads((SHOWCASE_ROOT / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["incident_ids"]) == {
        "REAL-INC-001",
        "REAL-INC-002",
        "REAL-INC-003",
        "REAL-INC-004",
        "REAL-INC-005",
    }
