"""M9.4: validates the demo-safe static showcase package (`showcase/`)
offline -- proves it can be loaded and trusted without a live backend.

Checks:
  - package loads with plain json.load only (no backend import required)
  - manifest.json's SHA-256 for every listed file matches the file on disk
  - no obvious secrets anywhere in the package
  - every evidence_id/retrieved_doc_id referenced by a replay.json resolves
    within that incident's evidence.json
  - every source_hashes value traces back to the frozen source manifest
  - all required files exist
  - model-validation optional sections are present-and-valid or explicitly skipped
  - replay.json and limitations.json schema-validate

Run with:
    python backend/scripts/validate_showcase_package.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluations.replay.contract import ReplayTranscript  # noqa: E402
from evaluations.replay.scrub import scan_value_for_secrets  # noqa: E402
from evaluations.showcase.limitations_schema import LimitationsDocument  # noqa: E402
from evaluations.showcase.package_schemas import ModelValidationSection, PackageManifest  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
SHOWCASE_ROOT = REPO_ROOT / "showcase"
FREEZE_MANIFEST_PATH = REPO_ROOT / "backend" / "evaluations" / "manifests" / "showcase_source_freeze_v1.json"

REQUIRED_TOP_LEVEL_FILES = ["manifest.json", "build_metadata.json", "limitations.json"]
REQUIRED_PER_INCIDENT_FILES = ["replay.json", "summary.json", "evidence.json", "forensic.json"]
REQUIRED_RETRIEVAL_FILES = ["corpus_manifest.json", "retrieval_examples.json", "phase_b_seed_manifest.json"]
REQUIRED_COMPARISON_FILES = ["real_inc_001_002_003_evolution.json", "model_comparison_by_incident.json"]
REQUIRED_MODEL_VALIDATION_FILES = ["results.json", "summary.json", "embedding_results.json", "embedding_summary.json"]
INCIDENT_IDS = ["REAL-INC-001", "REAL-INC-002", "REAL-INC-003"]


class ValidationFailure(Exception):
    pass


def _sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def check_required_files_exist() -> list[str]:
    errors = []
    for name in REQUIRED_TOP_LEVEL_FILES:
        if not (SHOWCASE_ROOT / name).is_file():
            errors.append(f"missing required file: {name}")
    for incident_id in INCIDENT_IDS:
        for name in REQUIRED_PER_INCIDENT_FILES:
            if not (SHOWCASE_ROOT / "incidents" / incident_id / name).is_file():
                errors.append(f"missing required file: incidents/{incident_id}/{name}")
    for name in REQUIRED_RETRIEVAL_FILES:
        if not (SHOWCASE_ROOT / "retrieval" / name).is_file():
            errors.append(f"missing required file: retrieval/{name}")
    for name in REQUIRED_COMPARISON_FILES:
        if not (SHOWCASE_ROOT / "comparisons" / name).is_file():
            errors.append(f"missing required file: comparisons/{name}")
    for name in REQUIRED_MODEL_VALIDATION_FILES:
        if not (SHOWCASE_ROOT / "model-validation" / name).is_file():
            errors.append(f"missing required file: model-validation/{name}")
    return errors


def check_manifest_hashes() -> list[str]:
    manifest_path = SHOWCASE_ROOT / "manifest.json"
    manifest = PackageManifest.model_validate(_load_json(manifest_path))
    errors = []
    for entry in manifest.package_files:
        file_path = SHOWCASE_ROOT / entry.path
        if not file_path.is_file():
            errors.append(f"manifest references missing file: {entry.path}")
            continue
        actual_hash = _sha256_of(file_path)
        if actual_hash != entry.sha256:
            errors.append(f"hash mismatch for {entry.path}: manifest={entry.sha256[:12]} actual={actual_hash[:12]}")
    on_disk_files = {
        str(p.relative_to(SHOWCASE_ROOT)) for p in SHOWCASE_ROOT.rglob("*") if p.is_file() and p.name != "manifest.json"
    }
    manifest_files = {entry.path for entry in manifest.package_files}
    unlisted = on_disk_files - manifest_files
    if unlisted:
        errors.append(f"files present on disk but not listed in manifest.json: {sorted(unlisted)}")
    return errors


def check_no_secrets() -> list[str]:
    errors = []
    for path in sorted(SHOWCASE_ROOT.rglob("*.json")):
        data = _load_json(path)
        violations = scan_value_for_secrets(data)
        if violations:
            errors.append(f"{path.relative_to(SHOWCASE_ROOT)}: {violations}")
    return errors


def check_source_hashes_are_frozen() -> list[str]:
    errors = []
    freeze = _load_json(FREEZE_MANIFEST_PATH)["sources"]
    known_hashes = {entry["sha256"] for entry in freeze.values()}
    for incident_id in INCIDENT_IDS:
        replay = _load_json(SHOWCASE_ROOT / "incidents" / incident_id / "replay.json")
        for label, hash_value in replay["source_hashes"].items():
            if hash_value not in known_hashes:
                errors.append(f"{incident_id}/replay.json source_hashes[{label}]={hash_value[:12]} not present in frozen source manifest")
    return errors


def check_evidence_ids_resolve() -> list[str]:
    errors = []
    for incident_id in INCIDENT_IDS:
        replay = _load_json(SHOWCASE_ROOT / "incidents" / incident_id / "replay.json")
        evidence = _load_json(SHOWCASE_ROOT / "incidents" / incident_id / "evidence.json")
        known_ids = {entry["evidence_id"] for entry in evidence["entries"]}
        for event in replay["timeline_events"]:
            for evidence_id in event["evidence_ids"]:
                if evidence_id not in known_ids:
                    errors.append(f"{incident_id}: evidence_id {evidence_id!r} in replay.json not present in evidence.json")
            for doc_id in event["retrieved_doc_ids"]:
                if doc_id not in known_ids:
                    errors.append(f"{incident_id}: retrieved_doc_id {doc_id!r} in replay.json not present in evidence.json")
    return errors


def check_replay_schema_valid() -> list[str]:
    errors = []
    for incident_id in INCIDENT_IDS:
        path = SHOWCASE_ROOT / "incidents" / incident_id / "replay.json"
        try:
            ReplayTranscript.model_validate(_load_json(path))
        except Exception as error:
            errors.append(f"{incident_id}/replay.json failed schema validation: {error}")
    return errors


def check_limitations_schema_valid() -> list[str]:
    try:
        LimitationsDocument.model_validate(_load_json(SHOWCASE_ROOT / "limitations.json"))
    except Exception as error:
        return [f"limitations.json failed schema validation: {error}"]
    return []


def check_model_validation_sections() -> list[str]:
    errors = []
    for name in REQUIRED_MODEL_VALIDATION_FILES:
        path = SHOWCASE_ROOT / "model-validation" / name
        data = _load_json(path)
        if "status" in data and set(data.keys()) <= set(ModelValidationSection.model_fields.keys()):
            try:
                ModelValidationSection.model_validate(data)
            except Exception as error:
                errors.append(f"model-validation/{name}: {error}")
        # else: real M9.3 content is present; presence + valid JSON is sufficient here,
        # M9.3's own tests validate its internal schema in depth.
    return errors


def check_package_loads_without_backend() -> list[str]:
    """Plain json.load over every file in the package, proving no file
    requires a backend import or live connection to be read."""
    errors = []
    for path in SHOWCASE_ROOT.rglob("*.json"):
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except Exception as error:
            errors.append(f"{path.relative_to(SHOWCASE_ROOT)}: not valid standalone JSON: {error}")
    return errors


CHECKS = [
    ("required files exist", check_required_files_exist),
    ("manifest hashes match disk", check_manifest_hashes),
    ("no secrets present", check_no_secrets),
    ("source hashes trace to frozen manifest", check_source_hashes_are_frozen),
    ("evidence IDs resolve", check_evidence_ids_resolve),
    ("replay JSON schema-valid", check_replay_schema_valid),
    ("limitations JSON schema-valid", check_limitations_schema_valid),
    ("model-validation sections present-or-skipped", check_model_validation_sections),
    ("package loads without backend (plain json.load)", check_package_loads_without_backend),
]


def main() -> int:
    if not SHOWCASE_ROOT.is_dir():
        print(f"FAIL: {SHOWCASE_ROOT} does not exist; run backend/scripts/build_showcase_package.py first.")
        return 1

    all_errors: list[str] = []
    for label, check in CHECKS:
        errors = check()
        status = "PASS" if not errors else "FAIL"
        print(f"[{status}] {label}")
        for error in errors:
            print(f"    - {error}")
        all_errors.extend(errors)

    if all_errors:
        print(f"\nFAIL: {len(all_errors)} validation error(s).")
        return 1
    print("\nPASS: showcase package validated offline.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
