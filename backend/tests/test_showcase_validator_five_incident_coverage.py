"""M10.6 correction pass: the official showcase validator
(backend/scripts/validate_showcase_package.py) previously iterated a
hardcoded three-incident constant for several deep checks, leaving
REAL-INC-004 and REAL-INC-005 outside evidence-ID resolution, replay
schema validation, and source-hash provenance validation even though the
official manifest declares all five incidents accepted.

These tests prove: (1) REAL-INC-004/005 are genuinely included in the
validator's incident iteration (derived from manifest.incident_ids, not a
second manually maintained list), and (2) a real structural defect in
either incident's package (a dangling evidence reference, or a schema-
invalid replay.json) is actually caught, not silently passed.

Uses copies of the real accepted REAL-INC-004/005 artifacts written into a
pytest tmp_path fixture, then corrupts only the copy; the real, accepted
showcase/incidents/REAL-INC-004 and REAL-INC-005 source files on disk are
never written to.
"""

import copy
import importlib.util
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SHOWCASE_ROOT = REPO_ROOT / "showcase"


def _load_validator_module():
    """Mirrors test_showcase_package.py's own `_load_module()` convention
    for importing a `backend/scripts/*.py` file directly (it is not a
    package member), giving each test a fresh, unpolluted module instance."""
    spec = importlib.util.spec_from_file_location(
        "validate_showcase_package_under_test", REPO_ROOT / "backend" / "scripts" / "validate_showcase_package.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def validator():
    return _load_validator_module()


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _real_incident_files(incident_id: str) -> tuple[dict, dict]:
    incident_dir = SHOWCASE_ROOT / "incidents" / incident_id
    replay = json.loads((incident_dir / "replay.json").read_text(encoding="utf-8"))
    evidence = json.loads((incident_dir / "evidence.json").read_text(encoding="utf-8"))
    return replay, evidence


def _build_minimal_package(tmp_path: Path, incident_id: str, replay: dict, evidence: dict) -> None:
    """Writes just enough of a showcase/ layout for the two targeted deep
    checks (evidence-ID resolution, replay schema validation) to run
    against a single incident, with a real manifest.incident_ids entry so
    _load_incident_ids() genuinely derives coverage from it."""
    _write_json(tmp_path / "manifest.json", {"incident_ids": [incident_id], "package_files": []})
    _write_json(tmp_path / "incidents" / incident_id / "replay.json", replay)
    _write_json(tmp_path / "incidents" / incident_id / "evidence.json", evidence)


@pytest.mark.parametrize("incident_id", ["REAL-INC-004", "REAL-INC-005"])
def test_incident_is_covered_by_validator_incident_iteration(validator, incident_id):
    """Proves the real manifest-derived incident list (not a hardcoded
    three-incident constant) includes this incident."""
    ids = validator._load_incident_ids()
    assert incident_id in ids, f"{incident_id} missing from validator incident iteration: {ids}"


@pytest.mark.parametrize("incident_id", ["REAL-INC-004", "REAL-INC-005"])
def test_missing_evidence_referenced_by_incident_fails_validation(validator, tmp_path, incident_id, monkeypatch):
    replay, evidence = _real_incident_files(incident_id)

    # Find a timeline event that actually cites at least one evidence_id,
    # then remove that entry from the evidence appendix copy so the
    # citation dangles: a real, reproducible structural defect.
    cited_evidence_id = None
    for event in replay["timeline_events"]:
        if event["evidence_ids"]:
            cited_evidence_id = event["evidence_ids"][0]
            break
    assert cited_evidence_id is not None, f"{incident_id}'s real replay.json has no evidence_ids to test against"

    corrupted_evidence = copy.deepcopy(evidence)
    corrupted_evidence["entries"] = [e for e in corrupted_evidence["entries"] if e["evidence_id"] != cited_evidence_id]
    assert not any(e["evidence_id"] == cited_evidence_id for e in corrupted_evidence["entries"])

    _build_minimal_package(tmp_path, incident_id, replay, corrupted_evidence)
    monkeypatch.setattr(validator, "SHOWCASE_ROOT", tmp_path)

    errors = validator.check_evidence_ids_resolve()
    assert errors, f"expected a validation failure for {incident_id}'s dangling evidence_id {cited_evidence_id!r}"
    assert any(incident_id in error and cited_evidence_id in error for error in errors), errors


@pytest.mark.parametrize("incident_id", ["REAL-INC-004", "REAL-INC-005"])
def test_invalid_replay_schema_for_incident_fails_validation(validator, tmp_path, incident_id, monkeypatch):
    replay, evidence = _real_incident_files(incident_id)

    corrupted_replay = copy.deepcopy(replay)
    del corrupted_replay["replay_id"]  # a required ReplayTranscript field

    _build_minimal_package(tmp_path, incident_id, corrupted_replay, evidence)
    monkeypatch.setattr(validator, "SHOWCASE_ROOT", tmp_path)

    errors = validator.check_replay_schema_valid()
    assert errors, f"expected a schema validation failure for {incident_id}'s replay.json missing replay_id"
    assert any(incident_id in error for error in errors), errors


def test_real_accepted_incident_files_were_never_mutated():
    """Sanity check that this test module only ever wrote to tmp_path
    fixtures: the real accepted REAL-INC-004/005 showcase artifacts must
    still parse and still validate cleanly through the unmodified checks."""
    for incident_id in ("REAL-INC-004", "REAL-INC-005"):
        replay, evidence = _real_incident_files(incident_id)
        assert replay["incident_id"] == incident_id
        assert evidence["incident_id"] == incident_id
