"""M9.4: builds the demo-safe static showcase package (`showcase/`).

Derives every file from already-accepted/already-generated source
artifacts. Fails closed if a required upstream artifact (Phase B corpus
manifest, retrieval evidence report, source freeze manifest, limitations
document) is missing -- it does not silently skip a required section.
Model-validation sections (M9.3) are explicitly marked "skipped" with a
reason when M9.3 has not yet produced output, per M9's execution order
(showcase package must build successfully with model validation skipped
before any live model/embedding calls are made).

Run with:
    python backend/scripts/build_showcase_package.py
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluations.replay.build_replay import (  # noqa: E402
    build_real_inc_001_transcript,
    build_real_inc_002_transcript,
    build_real_inc_003_transcript,
    build_real_inc_004_transcript,
    build_real_inc_005_transcript,
)
from evaluations.showcase.build_package import (  # noqa: E402
    FREEZE_MANIFEST_PATH,
    PHASE_B_MANIFEST_PATH,
    RETRIEVAL_EVIDENCE_PATH,
    SEMANTIC_GROUNDING_EVAL_SUMMARY_PATH,
    SEMANTIC_GROUNDING_REAL_INC_001_FALSIFICATION_PATH,
    SEMANTIC_GROUNDING_REAL_INC_005_FALSIFICATION_PATH,
    SHOWCASE_ROOT,
    build_corpus_summary,
    build_evidence_appendix,
    build_forensic_package,
    build_incident_evolution_comparison,
    build_incident_summary,
    build_model_validation_sections,
    build_multi_scenario_comparison,
)
from evaluations.showcase.package_schemas import PackageManifest, PackageManifestEntry
from evaluations.showcase.limitations_schema import LimitationsDocument

REPO_ROOT = Path(__file__).resolve().parents[2]
GENERATOR_VERSION = "build_showcase_package.py@m9.6"

INCIDENT_BUILDERS = {
    "REAL-INC-001": build_real_inc_001_transcript,
    "REAL-INC-002": build_real_inc_002_transcript,
    "REAL-INC-003": build_real_inc_003_transcript,
    "REAL-INC-004": build_real_inc_004_transcript,
    "REAL-INC-005": build_real_inc_005_transcript,
}


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _require(path: Path, message: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(message)


def build_incidents() -> list:
    transcripts = []
    for incident_id, builder in INCIDENT_BUILDERS.items():
        transcript = builder()
        transcripts.append(transcript)
        incident_dir = SHOWCASE_ROOT / "incidents" / incident_id

        _write_json(incident_dir / "replay.json", transcript.model_dump(mode="json"))
        _write_json(incident_dir / "summary.json", build_incident_summary(transcript).model_dump(mode="json"))
        _write_json(incident_dir / "evidence.json", build_evidence_appendix(transcript).model_dump(mode="json"))
        _write_json(incident_dir / "forensic.json", build_forensic_package(incident_id).model_dump(mode="json"))
        print(f"  incidents/{incident_id}/: replay.json, summary.json, evidence.json, forensic.json")
    return transcripts


def build_retrieval_section() -> None:
    _require(
        PHASE_B_MANIFEST_PATH,
        f"Missing {PHASE_B_MANIFEST_PATH.relative_to(REPO_ROOT)}; run backend/scripts/seed_phase_b_knowledge.py first.",
    )
    _require(
        RETRIEVAL_EVIDENCE_PATH,
        f"Missing {RETRIEVAL_EVIDENCE_PATH.relative_to(REPO_ROOT)}; run backend/scripts/build_phase_b_retrieval_evidence.py first.",
    )
    retrieval_dir = SHOWCASE_ROOT / "retrieval"
    phase_b_manifest = json.loads(PHASE_B_MANIFEST_PATH.read_text(encoding="utf-8"))
    retrieval_examples = json.loads(RETRIEVAL_EVIDENCE_PATH.read_text(encoding="utf-8"))

    _write_json(retrieval_dir / "phase_b_seed_manifest.json", phase_b_manifest)
    _write_json(retrieval_dir / "retrieval_examples.json", retrieval_examples)
    _write_json(retrieval_dir / "corpus_manifest.json", build_corpus_summary().model_dump(mode="json"))
    print("  retrieval/: phase_b_seed_manifest.json, retrieval_examples.json, corpus_manifest.json")


def build_comparisons_section(transcripts: list) -> None:
    comparisons_dir = SHOWCASE_ROOT / "comparisons"
    # Original three-incident (chaos-001-only) evolution comparison -- scope
    # this to REAL-INC-001/002/003 only, unchanged from M9, never mixing in
    # the M9.6 incidents (which get their own multi-scenario comparison below).
    original_three = [t for t in transcripts if t.incident_id in ("REAL-INC-001", "REAL-INC-002", "REAL-INC-003")]
    evolution = build_incident_evolution_comparison(original_three)
    _write_json(comparisons_dir / "real_inc_001_002_003_evolution.json", evolution.model_dump(mode="json"))

    # M9.6: multi-scenario comparison across all three distinct fault classes.
    multi_scenario = build_multi_scenario_comparison(transcripts)
    _write_json(comparisons_dir / "multi_scenario_real_incident_comparison.json", multi_scenario.model_dump(mode="json"))

    model_comparison_path = REPO_ROOT / "backend" / "evaluations" / "model_validation" / "model_comparison_by_incident.json"
    if model_comparison_path.is_file():
        payload = json.loads(model_comparison_path.read_text(encoding="utf-8"))
    else:
        payload = {
            "contract_version": "ARGUS_SHOWCASE_PACKAGE_V1",
            "status": "skipped",
            "skip_reason": "M9.3 model/embedding validation has not been run yet in this build.",
        }
    _write_json(comparisons_dir / "model_comparison_by_incident.json", payload)

    # M9.6 additive shadow comparison (REAL-INC-004/005 only) -- separate
    # file, never merged into the M9.3 payload above.
    m9_6_comparison_path = REPO_ROOT / "backend" / "evaluations" / "model_validation" / "m9_6_shadow_comparison_by_incident.json"
    if m9_6_comparison_path.is_file():
        m9_6_payload = json.loads(m9_6_comparison_path.read_text(encoding="utf-8"))
    else:
        m9_6_payload = {
            "contract_version": "ARGUS_SHOWCASE_PACKAGE_V1",
            "status": "skipped",
            "skip_reason": "M9.6 model shadow comparison has not been run yet in this build.",
        }
    _write_json(comparisons_dir / "model_comparison_by_incident_m9_6.json", m9_6_payload)

    print(
        "  comparisons/: real_inc_001_002_003_evolution.json, multi_scenario_real_incident_comparison.json, "
        "model_comparison_by_incident.json, model_comparison_by_incident_m9_6.json"
    )


def build_model_validation_section() -> None:
    section_dir = SHOWCASE_ROOT / "model-validation"
    sections = build_model_validation_sections()
    source_dir = REPO_ROOT / "backend" / "evaluations" / "model_validation"
    name_map = {
        "model_validation_results": "results.json",
        "model_validation_summary": "summary.json",
        "embedding_validation_results": "embedding_results.json",
        "embedding_validation_summary": "embedding_summary.json",
    }
    for source_name, output_name in name_map.items():
        section = sections[source_name]
        if section.status == "present":
            payload = json.loads((source_dir / f"{source_name}.json").read_text(encoding="utf-8"))
        else:
            payload = section.model_dump(mode="json")
        _write_json(section_dir / output_name, payload)
    statuses = {name: section.status for name, section in sections.items()}

    # M9.6 additive shadow round (REAL-INC-004/005) -- separate section,
    # never merged into the M9.3 files above.
    m9_6_name_map = {
        "m9_6_shadow_results": "m9_6_shadow_results.json",
        "m9_6_shadow_summary": "m9_6_shadow_summary.json",
    }
    m9_6_statuses = {}
    for source_name, output_name in m9_6_name_map.items():
        source_path = source_dir / f"{source_name}.json"
        if source_path.is_file():
            payload = json.loads(source_path.read_text(encoding="utf-8"))
            m9_6_statuses[source_name] = "present"
        else:
            payload = {
                "contract_version": "ARGUS_SHOWCASE_MODEL_VALIDATION_SECTION_V1",
                "status": "skipped",
                "skip_reason": "M9.6 model shadow comparison has not been run yet in this build.",
                "demo_safe": True,
            }
            m9_6_statuses[source_name] = "skipped"
        _write_json(section_dir / output_name, payload)

    print(f"  model-validation/: {statuses}, m9_6: {m9_6_statuses}")


def build_semantic_grounding_section() -> None:
    """M10.6 Phase C: copy the accepted M9.7 semantic-grounding evaluation
    artifacts into the package (verbatim, never transformed). Previously
    these three files existed under `showcase/semantic-grounding/` only
    because someone had copied them there by hand at some point in the
    past; this builder never produced them, so they were absent from
    `manifest.json`'s hash inventory. Fails closed like every other
    section: a missing accepted source artifact is a build error, not a
    silent skip, since the Lab's Grounding tab depends on all three.
    """
    _require(
        SEMANTIC_GROUNDING_EVAL_SUMMARY_PATH,
        f"Missing {SEMANTIC_GROUNDING_EVAL_SUMMARY_PATH.relative_to(REPO_ROOT)}; "
        "run the M9.7 semantic-grounding evaluation first.",
    )
    _require(
        SEMANTIC_GROUNDING_REAL_INC_001_FALSIFICATION_PATH,
        f"Missing {SEMANTIC_GROUNDING_REAL_INC_001_FALSIFICATION_PATH.relative_to(REPO_ROOT)}; "
        "run the M9.7 REAL-INC-001 falsification replay first.",
    )
    _require(
        SEMANTIC_GROUNDING_REAL_INC_005_FALSIFICATION_PATH,
        f"Missing {SEMANTIC_GROUNDING_REAL_INC_005_FALSIFICATION_PATH.relative_to(REPO_ROOT)}; "
        "run the M9.7 REAL-INC-005 falsification replay first.",
    )
    section_dir = SHOWCASE_ROOT / "semantic-grounding"
    _write_json(section_dir / "eval-summary.json", json.loads(SEMANTIC_GROUNDING_EVAL_SUMMARY_PATH.read_text(encoding="utf-8")))
    _write_json(
        section_dir / "real-inc-001-falsification.json",
        json.loads(SEMANTIC_GROUNDING_REAL_INC_001_FALSIFICATION_PATH.read_text(encoding="utf-8")),
    )
    _write_json(
        section_dir / "real-inc-005-falsification.json",
        json.loads(SEMANTIC_GROUNDING_REAL_INC_005_FALSIFICATION_PATH.read_text(encoding="utf-8")),
    )
    print("  semantic-grounding/: eval-summary.json, real-inc-001-falsification.json, real-inc-005-falsification.json")


def verify_limitations_present() -> LimitationsDocument:
    limitations_path = SHOWCASE_ROOT / "limitations.json"
    _require(limitations_path, f"Missing {limitations_path.relative_to(REPO_ROOT)}; run backend/scripts/build_limitations.py first.")
    return LimitationsDocument.model_validate(json.loads(limitations_path.read_text(encoding="utf-8")))


def _sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_build_metadata(source_freeze_hash: str) -> None:
    try:
        git_sha = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
    except Exception:
        git_sha = None
    metadata = {
        "contract_version": "ARGUS_SHOWCASE_PACKAGE_V1",
        "build_invoked_at": datetime.now(timezone.utc).isoformat(),
        "generator_version": GENERATOR_VERSION,
        "git_sha": git_sha,
        "source_freeze_manifest_sha256": source_freeze_hash,
    }
    _write_json(SHOWCASE_ROOT / "build_metadata.json", metadata)
    print("  build_metadata.json")


def write_final_manifest(transcripts, model_validation_status: str, limitations: LimitationsDocument) -> None:
    package_files = []
    for path in sorted(SHOWCASE_ROOT.rglob("*")):
        if path.is_dir():
            continue
        if path.name in ("manifest.json",):
            continue
        package_files.append(
            PackageManifestEntry(
                # M10.6 Phase C: always POSIX-style ("/"), never the OS-native
                # separator; a manifest built on Windows previously emitted
                # backslash-separated paths, which is not a valid relative
                # path when validated or consumed on a POSIX system.
                path=path.relative_to(SHOWCASE_ROOT).as_posix(),
                sha256=_sha256_of(path),
                size_bytes=path.stat().st_size,
            )
        )
    manifest = PackageManifest(
        demo_safe=True,
        incident_ids=sorted(t.incident_id for t in transcripts),
        model_validation_status=model_validation_status,
        known_limitations_count=limitations.limitation_count,
        package_files=package_files,
    )
    _write_json(SHOWCASE_ROOT / "manifest.json", manifest.model_dump(mode="json"))
    print(f"  manifest.json ({len(package_files)} files hashed)")


def main() -> None:
    _require(FREEZE_MANIFEST_PATH, "Missing showcase_source_freeze_v1.json; run backend/scripts/freeze_showcase_sources.py first.")
    source_freeze_hash = _sha256_of(FREEZE_MANIFEST_PATH)

    print("Building showcase/incidents/ ...")
    transcripts = build_incidents()

    print("Building showcase/retrieval/ ...")
    build_retrieval_section()

    print("Building showcase/comparisons/ ...")
    build_comparisons_section(transcripts)

    print("Building showcase/model-validation/ ...")
    build_model_validation_section()

    print("Building showcase/semantic-grounding/ ...")
    build_semantic_grounding_section()

    print("Verifying showcase/limitations.json ...")
    limitations = verify_limitations_present()

    print("Writing build_metadata.json ...")
    write_build_metadata(source_freeze_hash)

    model_validation_results_path = REPO_ROOT / "backend" / "evaluations" / "model_validation" / "model_validation_results.json"
    model_validation_status = "present" if model_validation_results_path.is_file() else "skipped"

    print("Writing manifest.json ...")
    write_final_manifest(transcripts, model_validation_status, limitations)

    print(f"\nShowcase package built at {SHOWCASE_ROOT.relative_to(REPO_ROOT)}/ (model_validation_status={model_validation_status}).")


if __name__ == "__main__":
    main()
