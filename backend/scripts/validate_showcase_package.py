"""M9.4: validates the demo-safe static showcase package (`showcase/`)
offline; proves it can be loaded and trusted without a live backend.

Checks:
  - package loads with plain json.load only (no backend import required)
  - manifest.json's SHA-256 for every listed file matches the file on disk
  - no obvious secrets anywhere in the package
  - every evidence_id/retrieved_doc_id referenced by a replay.json resolves
    within that incident's evidence.json
  - every source_hashes value matches its real provenance contract: the
    frozen showcase_source_freeze_v1.json registry for the original M9
    incidents, or a direct hash of the real accepted source artifact for
    incidents (M9.6's REAL-INC-004/005, and any future incident) that were
    never part of that frozen manifest
  - all required files exist
  - model-validation optional sections are present-and-valid or explicitly skipped
  - replay.json and limitations.json schema-validate

M10.6 correction pass: every deep check below covers every incident listed
in `manifest.json`'s own `incident_ids` (currently all five accepted
incidents, REAL-INC-001 through REAL-INC-005), not a manually maintained
subset. REAL-INC-004/005 are never silently excluded and are never forced
through a provenance check that does not actually apply to them.

Run with:
    python backend/scripts/validate_showcase_package.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluations.replay.build_replay import _find_single_run_path  # noqa: E402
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
# M10.6 Phase C: the Lab's Grounding tab (frontend/components/lab/grounding-tab.tsx)
# depends on all three of these; now produced and hashed by
# build_showcase_package.py's build_semantic_grounding_section() instead of
# existing on disk out of band.
REQUIRED_SEMANTIC_GROUNDING_FILES = ["eval-summary.json", "real-inc-001-falsification.json", "real-inc-005-falsification.json"]

# Fallback only: used when manifest.json itself cannot be read (e.g. it is
# the exact file missing, which check_required_files_exist must still be
# able to report). The manifest's own incident_ids is always preferred; see
# _load_incident_ids().
DEFAULT_INCIDENT_IDS = ["REAL-INC-001", "REAL-INC-002", "REAL-INC-003", "REAL-INC-004", "REAL-INC-005"]

# The original M9 incidents, whose replay.json source_hashes are validated
# against the frozen showcase_source_freeze_v1.json registry. Any accepted
# incident NOT in this set (M9.6's REAL-INC-004/005 today, and any future
# incident added the same way) is deliberately outside that frozen
# manifest by design (see evaluations/showcase/build_package.py's
# FORENSIC_FINDINGS_DIRECT_PATHS comment) and is validated instead against
# its own real, direct-hash provenance contract in
# check_source_hashes_are_provenance_valid().
FROZEN_MANIFEST_SOURCE_HASH_INCIDENT_IDS = {"REAL-INC-001", "REAL-INC-002", "REAL-INC-003"}


class ValidationFailure(Exception):
    pass


def _sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_incident_ids() -> list[str]:
    """The manifest's own `incident_ids` is the single source of truth for
    which incidents are part of the accepted package; every deep check
    below derives its incident coverage from here rather than from a
    second, independently maintained list. Falls back to scanning
    `showcase/incidents/`'s directory names, then to the historical
    five-incident default, only when manifest.json cannot itself be read."""
    manifest_path = SHOWCASE_ROOT / "manifest.json"
    if manifest_path.is_file():
        try:
            data = _load_json(manifest_path)
            ids = data.get("incident_ids")
            if isinstance(ids, list) and ids:
                return sorted(ids)
        except Exception:
            pass
    incidents_dir = SHOWCASE_ROOT / "incidents"
    if incidents_dir.is_dir():
        subdirs = sorted(p.name for p in incidents_dir.iterdir() if p.is_dir())
        if subdirs:
            return subdirs
    return DEFAULT_INCIDENT_IDS


def _direct_hash_source_paths(incident_id: str) -> dict[str, Path]:
    """Mirrors `evaluations.replay.build_replay`'s own hardcoded direct-hash
    source resolution for incidents outside the frozen M9 manifest (today:
    REAL-INC-004/005; the same pattern would apply to any future incident
    added the same way). Never re-derives the path convention
    independently: `run` is resolved via the same `_find_single_run_path()`
    the real builder uses, and the other two mirror its literal hardcoded
    paths exactly."""
    lower_id = incident_id.lower()
    return {
        "run": _find_single_run_path(incident_id),
        "forensic_findings": REPO_ROOT / "backend" / "evaluations" / "chaos" / "forensics" / incident_id / "findings.json",
        "causal_contract_comparison": (
            REPO_ROOT / "backend" / "evaluations" / "chaos" / "causal_contract_comparisons" / f"m9-6-{lower_id}-comparison-1" / "comparison.json"
        ),
    }


def check_required_files_exist() -> list[str]:
    errors = []
    for name in REQUIRED_TOP_LEVEL_FILES:
        if not (SHOWCASE_ROOT / name).is_file():
            errors.append(f"missing required file: {name}")
    for incident_id in _load_incident_ids():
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
    for name in REQUIRED_SEMANTIC_GROUNDING_FILES:
        if not (SHOWCASE_ROOT / "semantic-grounding" / name).is_file():
            errors.append(f"missing required file: semantic-grounding/{name}")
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
        p.relative_to(SHOWCASE_ROOT).as_posix() for p in SHOWCASE_ROOT.rglob("*") if p.is_file() and p.name != "manifest.json"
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


def check_source_hashes_are_provenance_valid() -> list[str]:
    errors: list[str] = []
    freeze = _load_json(FREEZE_MANIFEST_PATH)["sources"]
    known_hashes = {entry["sha256"] for entry in freeze.values()}

    for incident_id in _load_incident_ids():
        replay_path = SHOWCASE_ROOT / "incidents" / incident_id / "replay.json"
        if not replay_path.is_file():
            continue  # already reported by check_required_files_exist
        replay = _load_json(replay_path)
        source_hashes = replay.get("source_hashes", {})

        if incident_id in FROZEN_MANIFEST_SOURCE_HASH_INCIDENT_IDS:
            for label, hash_value in source_hashes.items():
                if hash_value not in known_hashes:
                    errors.append(
                        f"{incident_id}/replay.json source_hashes[{label}]={hash_value[:12]} "
                        "not present in frozen source manifest"
                    )
        else:
            # M9.6 provenance contract: this incident is deliberately not
            # part of the untouched M9 freeze, so its source_hashes are
            # validated against a fresh hash of its own real accepted
            # source artifacts instead (never silently skipped, and never
            # forced through the frozen-manifest check above, which does
            # not describe how this incident's hashes were actually
            # produced).
            try:
                direct_paths = _direct_hash_source_paths(incident_id)
            except FileNotFoundError as error:
                errors.append(f"{incident_id}: cannot resolve direct-hash provenance source artifacts: {error}")
                continue
            for label, source_path in direct_paths.items():
                if label not in source_hashes:
                    errors.append(
                        f"{incident_id}/replay.json is missing source_hashes[{label}], required by its "
                        "direct-hash provenance contract"
                    )
                    continue
                if not source_path.is_file():
                    errors.append(f"{incident_id}: direct-hash provenance source missing on disk: {source_path.relative_to(REPO_ROOT)}")
                    continue
                actual_hash = _sha256_of(source_path)
                if actual_hash != source_hashes[label]:
                    errors.append(
                        f"{incident_id}/replay.json source_hashes[{label}]={source_hashes[label][:12]} does not "
                        f"match its real accepted source file {source_path.relative_to(REPO_ROOT)} (actual={actual_hash[:12]})"
                    )
    return errors


def check_evidence_ids_resolve() -> list[str]:
    errors = []
    for incident_id in _load_incident_ids():
        incident_dir = SHOWCASE_ROOT / "incidents" / incident_id
        if not (incident_dir / "replay.json").is_file() or not (incident_dir / "evidence.json").is_file():
            continue  # already reported by check_required_files_exist
        replay = _load_json(incident_dir / "replay.json")
        evidence = _load_json(incident_dir / "evidence.json")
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
    for incident_id in _load_incident_ids():
        path = SHOWCASE_ROOT / "incidents" / incident_id / "replay.json"
        if not path.is_file():
            continue  # already reported by check_required_files_exist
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
    ("source hashes match their real provenance contract", check_source_hashes_are_provenance_valid),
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
