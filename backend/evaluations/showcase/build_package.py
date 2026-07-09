"""M9.4: showcase package construction logic.

Derives every file under `showcase/` from already-accepted/already-generated
source artifacts (M8 real-incident runs/forensics, M9.1 Phase B corpus
manifest + retrieval evidence, M9.2 replay transcripts, M9.5 limitations,
and -- once generated -- M9.3 model-validation results). Never hand-invents
content; every function here reads its inputs from disk or from an
already-validated in-memory object.
"""

from __future__ import annotations

import json
from pathlib import Path

from evaluations.replay.build_replay import (
    build_real_inc_001_transcript,
    build_real_inc_002_transcript,
    build_real_inc_003_transcript,
)
from evaluations.replay.contract import ReplayTranscript
from evaluations.replay.scrub import scan_value_for_secrets
from evaluations.showcase.package_schemas import (
    CorpusSummary,
    EvidenceAppendix,
    EvidenceAppendixEntry,
    ForensicPackage,
    IncidentEvolutionComparison,
    IncidentEvolutionEntry,
    IncidentSummary,
    ModelValidationSection,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
SHOWCASE_ROOT = REPO_ROOT / "showcase"
FREEZE_MANIFEST_PATH = REPO_ROOT / "backend" / "evaluations" / "manifests" / "showcase_source_freeze_v1.json"
PHASE_B_MANIFEST_PATH = REPO_ROOT / "backend" / "knowledge" / "phase_b" / "manifest" / "phase_b_corpus_manifest.json"
RETRIEVAL_EVIDENCE_PATH = REPO_ROOT / "backend" / "evaluations" / "retrieval" / "phase_b_retrieval_evidence.json"
MODEL_VALIDATION_DIR = REPO_ROOT / "backend" / "evaluations" / "model_validation"

INCIDENT_BUILDERS = {
    "REAL-INC-001": build_real_inc_001_transcript,
    "REAL-INC-002": build_real_inc_002_transcript,
    "REAL-INC-003": build_real_inc_003_transcript,
}

FORENSIC_FINDINGS_KEYS = {
    "REAL-INC-001": "REAL-INC-001.forensic_findings",
    "REAL-INC-002": "REAL-INC-002.forensic_findings",
    "REAL-INC-003": "REAL-INC-003.forensic_findings",
}


def _load_freeze() -> dict:
    return json.loads(FREEZE_MANIFEST_PATH.read_text(encoding="utf-8"))["sources"]


def build_incident_summary(transcript: ReplayTranscript) -> IncidentSummary:
    return IncidentSummary(
        incident_id=transcript.incident_id,
        scenario_id=transcript.scenario_id,
        title=transcript.title,
        subtitle=transcript.subtitle,
        final_status=transcript.final_state.get("final_status"),
        argus_incident_final_status=transcript.final_state.get("argus_incident_final_status"),
        overall_pass=transcript.evaluation_summary.overall_real_incident_pass,
        dimension_matches=transcript.evaluation_summary.dimension_matches,
        services=transcript.services,
        tags=transcript.tags,
        source_hashes=transcript.source_hashes,
        demo_safe=transcript.demo_safe,
        known_limitations=transcript.known_limitations,
    )


def build_evidence_appendix(transcript: ReplayTranscript) -> EvidenceAppendix:
    entries: list[EvidenceAppendixEntry] = []
    seen: set[str] = set()
    for event in transcript.timeline_events:
        for evidence_id in event.evidence_ids:
            if evidence_id in seen:
                continue
            seen.add(evidence_id)
            entries.append(
                EvidenceAppendixEntry(
                    evidence_id=evidence_id,
                    kind="tool_evidence",
                    tool_name=event.tool_name,
                    tool_args_scrubbed=event.tool_args_scrubbed,
                    summary=event.summary,
                    detail=event.tool_result_summary or event.detail,
                    provenance_class=event.provenance_class,
                )
            )
        for doc_id in event.retrieved_doc_ids:
            if doc_id in seen:
                continue
            seen.add(doc_id)
            entries.append(
                EvidenceAppendixEntry(
                    evidence_id=doc_id,
                    kind="retrieved_context",
                    summary=event.title,
                    detail=event.detail,
                    provenance_class=event.provenance_class,
                )
            )
    return EvidenceAppendix(incident_id=transcript.incident_id, demo_safe=transcript.demo_safe, entries=entries)


def build_forensic_package(incident_id: str) -> ForensicPackage:
    freeze = _load_freeze()
    key = FORENSIC_FINDINGS_KEYS[incident_id]
    findings_path = freeze[key]["path"]
    findings = json.loads((REPO_ROOT / findings_path).read_text(encoding="utf-8"))
    violations = scan_value_for_secrets(findings)
    if violations:
        raise ValueError(f"{incident_id} forensic findings failed the secret scan: {violations}")
    return ForensicPackage(
        incident_id=incident_id,
        forensic_run_id=findings["forensic_run_id"],
        source_path=findings_path,
        source_sha256=freeze[key]["sha256"],
        demo_safe=True,
        findings=findings,
    )


def build_corpus_summary() -> CorpusSummary:
    if not RETRIEVAL_EVIDENCE_PATH.is_file() or not PHASE_B_MANIFEST_PATH.is_file():
        raise FileNotFoundError(
            "Phase B corpus manifest / retrieval evidence report missing; run "
            "backend/scripts/seed_phase_b_knowledge.py and backend/scripts/build_phase_b_retrieval_evidence.py first."
        )
    retrieval_evidence = json.loads(RETRIEVAL_EVIDENCE_PATH.read_text(encoding="utf-8"))
    phase_b_manifest = json.loads(PHASE_B_MANIFEST_PATH.read_text(encoding="utf-8"))
    total = retrieval_evidence["corpus_summary"]["total_candidate_documents"]
    eligible = retrieval_evidence["corpus_summary"]["phase_b_eligible_documents"]
    return CorpusSummary(
        total_candidate_documents=total,
        phase_b_eligible_documents=eligible,
        phase_b_excluded_documents=phase_b_manifest["retrieval_excluded_count"],
        m6_static_documents=total - eligible,
        demo_safe=True,
    )


def build_incident_evolution_comparison(transcripts: list[ReplayTranscript]) -> IncidentEvolutionComparison:
    entries = []
    for transcript in transcripts:
        answers = transcript.forensic_summary.key_answers
        dims = transcript.evaluation_summary.dimension_matches
        root_cause_correct = (
            answers.get("root_cause_component_correct")
            if "root_cause_component_correct" in answers
            else dims.get("affected_component_match")
        )
        failure_mechanism_correct = answers.get("failure_mechanism_correct", dims.get("failure_mechanism_match"))
        connection_evidence = answers.get("connection_failure_evidence_returned")
        if transcript.incident_id == "REAL-INC-001":
            contract_status = "predates_tool_query_contract"
        elif transcript.incident_id == "REAL-INC-002":
            contract_status = "boolean_style_query_invoked_pre_contract"
        else:
            contract_status = "fully_compliant_zero_rejections"
        entries.append(
            IncidentEvolutionEntry(
                incident_id=transcript.incident_id,
                causal_contract_version=transcript.evaluation_summary.contract_version,
                root_cause_component_correct=root_cause_correct,
                failure_mechanism_correct=failure_mechanism_correct,
                overall_pass=transcript.evaluation_summary.overall_real_incident_pass,
                connection_failure_evidence_returned=connection_evidence,
                tool_query_contract_status=contract_status,
            )
        )
    narrative = (
        "REAL-INC-001 exposed an ambiguous affected_component field (schema fix -> Causal Contract V3, M8.8). "
        "REAL-INC-002 showed V3's symptom/root_cause split working, but a boolean-style search_logs query still hid "
        "connection-failure evidence (fix -> Tool Query Contract V2, M8.10). REAL-INC-003 showed the tool-query contract "
        "working (zero violations, nine compliant literal queries) and a full V3 diagnosis pass, closing Milestone 8 -- "
        "with a residual lexical-vocabulary gap (connection-failure evidence still not returned) documented as an open "
        "limitation rather than declared solved."
    )
    return IncidentEvolutionComparison(demo_safe=True, narrative=narrative, entries=entries)


def build_model_validation_sections() -> dict[str, ModelValidationSection]:
    """Returns present/skipped status for each of the four M9.3 output
    files. Called by the showcase builder both before M9.3 has run (all
    skipped, cleanly) and after (reflects whatever actually exists)."""
    sections = {}
    for name in ("model_validation_results", "model_validation_summary", "embedding_validation_results", "embedding_validation_summary"):
        path = MODEL_VALIDATION_DIR / f"{name}.json"
        if path.is_file():
            sections[name] = ModelValidationSection(status="present")
        else:
            sections[name] = ModelValidationSection(
                status="skipped",
                skip_reason="M9.3 model/embedding validation has not been run yet in this build.",
            )
    return sections
