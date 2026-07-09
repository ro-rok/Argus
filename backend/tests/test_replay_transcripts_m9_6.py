"""M9.6: replay transcript export tests for REAL-INC-004/005 -- mirrors
test_replay_transcripts.py's coverage for REAL-INC-001/002/003, adapted for
the fact that these two incidents are NOT in the untouched M9 frozen
showcase_source_freeze_v1.json (their source hashes are computed directly
from disk instead -- see build_replay.py's _sha256_of/_find_single_run_path).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from evaluations.replay.build_replay import (
    _find_single_run_path,
    build_real_inc_004_transcript,
    build_real_inc_005_transcript,
)
from evaluations.replay.contract import RENDERABLE_AS_ORIGINAL_INVESTIGATION, ReplayTranscript
from evaluations.replay.scrub import scan_value_for_secrets

REPO_ROOT = Path(__file__).resolve().parents[2]
SHOWCASE_INCIDENTS_DIR = REPO_ROOT / "showcase" / "incidents"

BUILDERS = {
    "REAL-INC-004": build_real_inc_004_transcript,
    "REAL-INC-005": build_real_inc_005_transcript,
}

FORENSIC_FINDINGS_PATHS = {
    "REAL-INC-004": REPO_ROOT / "backend" / "evaluations" / "chaos" / "forensics" / "REAL-INC-004" / "findings.json",
    "REAL-INC-005": REPO_ROOT / "backend" / "evaluations" / "chaos" / "forensics" / "REAL-INC-005" / "findings.json",
}


def _sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _collect_evidence_id_universe(run: dict) -> set[str]:
    universe: set[str] = set()

    def _collect_from_hypothesis(hyp: dict | None):
        if not hyp:
            return
        for value in hyp.values():
            if isinstance(value, dict) and "evidence_references" in value:
                for ref in value["evidence_references"]:
                    universe.add(ref["evidence_id"])

    _collect_from_hypothesis(run.get("structured_causal_hypothesis"))
    _collect_from_hypothesis(run.get("structured_causal_hypothesis_v3"))
    for entry in run.get("evidence_trace") or []:
        universe.add(entry["evidence_id"])
    for chunk in run.get("retrieved_context_trace") or []:
        universe.add(chunk["evidence_id"])
    return universe


@pytest.fixture(scope="module", params=list(BUILDERS.keys()))
def transcript(request) -> ReplayTranscript:
    return BUILDERS[request.param]()


def test_both_incidents_export():
    for incident_id, builder in BUILDERS.items():
        t = builder()
        assert t.incident_id == incident_id


def test_transcript_validates_against_contract(transcript):
    assert transcript.contract_version == "ARGUS_INVESTIGATION_REPLAY_V1"
    assert len(transcript.timeline_events) > 0


def test_sequence_indices_are_dense_and_sorted(transcript):
    indices = [e.sequence_index for e in transcript.timeline_events]
    assert indices == list(range(len(indices)))


def test_every_event_has_source_or_historical_unavailable_reason(transcript):
    for event in transcript.timeline_events:
        if event.provenance_class == "historical_unavailable":
            assert event.historical_unavailable_reason
        elif event.provenance_class == "forensic_inference":
            assert event.forensic_source
        elif event.provenance_class == "evaluator_result":
            assert event.evaluator_contract


def test_only_runtime_observed_or_artifact_derived_render_as_original_investigation(transcript):
    for event in transcript.timeline_events:
        if event.presentation_role == "agent_said":
            assert event.provenance_class in RENDERABLE_AS_ORIGINAL_INVESTIGATION or event.provenance_class == "forensic_inference"
        if event.provenance_class == "showcase_annotation":
            assert event.presentation_role != "agent_said"


def test_source_hashes_match_the_real_on_disk_artifacts(transcript):
    """Unlike REAL-INC-001/002/003 (checked against the frozen M9 manifest),
    REAL-INC-004/005's source_hashes are computed directly from the current
    on-disk artifacts -- proves no drift between what the transcript claims
    and what is actually on disk right now."""
    run_path = _find_single_run_path(transcript.incident_id)
    findings_path = FORENSIC_FINDINGS_PATHS[transcript.incident_id]
    assert transcript.source_hashes["run"] == _sha256_of(run_path)
    assert transcript.source_hashes["forensic_findings"] == _sha256_of(findings_path)


def test_evidence_ids_reference_real_run_evidence(transcript):
    run_path = _find_single_run_path(transcript.incident_id)
    run = json.loads(run_path.read_text(encoding="utf-8"))
    universe = _collect_evidence_id_universe(run)
    for event in transcript.timeline_events:
        for evidence_id in event.evidence_ids:
            assert evidence_id in universe, f"{transcript.incident_id}/{event.event_id}: evidence_id {evidence_id!r} not found in source run evidence universe"
        for doc_id in event.retrieved_doc_ids:
            assert doc_id in universe, f"{transcript.incident_id}/{event.event_id}: retrieved_doc_id {doc_id!r} not found in source run evidence universe"


def test_no_secrets_in_transcript(transcript):
    violations = scan_value_for_secrets(transcript.model_dump(mode="json"))
    assert not violations, f"{transcript.incident_id}: secret-shaped content found: {violations}"


def test_no_raw_environment_variable_dumps(transcript):
    serialized = transcript.model_dump_json()
    for marker in ("GROQ_API_KEY", "OPENAI_API_KEY", "MONGODB_URI", "REDIS_URL", "os.environ"):
        assert marker not in serialized


def test_no_chaos_injection_vocabulary_leaked(transcript):
    """The replay must never leak the underlying fault-injection mechanics
    (netem/stress-ng/exact scenario thresholds) as if they were the agent's
    own diagnostic reasoning -- mirrors the alert-payload contamination
    boundary already enforced for the live alert itself."""
    serialized = transcript.model_dump_json().lower()
    for forbidden in ("netem", "stress-ng", "tc qdisc", "injected_latency_ms", "safety_cap_percent"):
        assert forbidden not in serialized


def test_no_unbounded_raw_prompt_text(transcript):
    MAX_REASONABLE_FIELD_CHARS = 3000
    for event in transcript.timeline_events:
        for field_name in ("summary", "detail", "tool_result_summary"):
            value = getattr(event, field_name)
            if value:
                assert len(value) < MAX_REASONABLE_FIELD_CHARS, f"{event.event_id}.{field_name} is {len(value)} chars"


def test_exported_json_file_matches_freshly_built_transcript(transcript):
    output_path = SHOWCASE_INCIDENTS_DIR / transcript.incident_id / "replay.json"
    assert output_path.is_file(), "run backend/scripts/build_showcase_package.py to generate this file"
    on_disk = json.loads(output_path.read_text(encoding="utf-8"))
    fresh = transcript.model_dump(mode="json")
    assert on_disk == fresh


def test_exported_json_loads_with_plain_json_only():
    for incident_id in BUILDERS:
        path = SHOWCASE_INCIDENTS_DIR / incident_id / "replay.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["incident_id"] == incident_id
        assert data["contract_version"] == "ARGUS_INVESTIGATION_REPLAY_V1"
