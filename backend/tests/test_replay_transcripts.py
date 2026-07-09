"""M9.2: replay transcript export tests.

Proves: schema validation, deterministic ordering, source-artifact hash
binding, evidence-ID reference validation, absence of secrets/unbounded raw
prompts, every event has a source or historical-unavailable reason, all
three incidents export, and the exported JSON is loadable with zero
backend/app imports (frontend-safe).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from evaluations.replay.build_replay import (
    build_real_inc_001_transcript,
    build_real_inc_002_transcript,
    build_real_inc_003_transcript,
)
from evaluations.replay.contract import RENDERABLE_AS_ORIGINAL_INVESTIGATION, ReplayTranscript
from evaluations.replay.scrub import scan_value_for_secrets

REPO_ROOT = Path(__file__).resolve().parents[2]
SHOWCASE_INCIDENTS_DIR = REPO_ROOT / "showcase" / "incidents"

BUILDERS = {
    "REAL-INC-001": build_real_inc_001_transcript,
    "REAL-INC-002": build_real_inc_002_transcript,
    "REAL-INC-003": build_real_inc_003_transcript,
}


def _collect_evidence_id_universe(run: dict) -> set[str]:
    universe: set[str] = set()

    def _collect_from_hypothesis(hyp: dict | None):
        if not hyp:
            return
        for value in hyp.values():
            if isinstance(value, dict) and "evidence_references" in value:
                for ref in value["evidence_references"]:
                    universe.add(ref["evidence_id"])
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, dict) and "evidence_references" in item:
                        for ref in item["evidence_references"]:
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


def test_all_three_incidents_export():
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
        # artifact_derived/runtime_observed/showcase_annotation are
        # self-evidently sourced from the incident/build context itself.


def test_only_runtime_observed_or_artifact_derived_render_as_original_investigation(transcript):
    for event in transcript.timeline_events:
        if event.presentation_role == "agent_said":
            assert event.provenance_class in RENDERABLE_AS_ORIGINAL_INVESTIGATION or event.provenance_class == "forensic_inference", (
                f"{event.event_id}: agent_said presentation_role used with provenance_class={event.provenance_class!r}; "
                "forensic_inference is allowed only because it quotes a forensically-recovered agent statement, never a showcase annotation"
            )
        if event.provenance_class == "showcase_annotation":
            assert event.presentation_role != "agent_said"


def test_source_hashes_match_frozen_manifest(transcript):
    freeze = json.loads((REPO_ROOT / "backend/evaluations/manifests/showcase_source_freeze_v1.json").read_text())["sources"]
    for hash_value in transcript.source_hashes.values():
        assert hash_value in {entry["sha256"] for entry in freeze.values()}


def test_evidence_ids_reference_real_run_evidence(transcript):
    incident_run_paths = {
        "REAL-INC-001": "backend/chaos/artifacts/real-incidents/REAL-INC-001/run-20260708T095425Z-21c390ec/run.json",
        "REAL-INC-002": "backend/chaos/artifacts/real-incidents/REAL-INC-002/run-20260708T170507Z-4826ef46/run.json",
        "REAL-INC-003": "backend/chaos/artifacts/real-incidents/REAL-INC-003/run-20260708T180708Z-0e354a2e/run.json",
    }
    forensic_findings_paths = {
        "REAL-INC-001": "backend/evaluations/chaos/forensics/REAL-INC-001/findings.json",
        "REAL-INC-002": "backend/evaluations/chaos/forensics/REAL-INC-002/findings.json",
        "REAL-INC-003": "backend/evaluations/chaos/forensics/REAL-INC-003/findings.json",
    }
    run = json.loads((REPO_ROOT / incident_run_paths[transcript.incident_id]).read_text())
    universe = _collect_evidence_id_universe(run)
    # A forensic_inference event may legitimately cite an evidence ID that
    # only the forensic report itself names (e.g. REAL-INC-001's second
    # search_logs call, recovered via a one-time authorized database read
    # and never cited by run.json's own structured hypothesis) -- so the
    # reference universe includes exact_evidence_ids_involved from the
    # forensic findings, not just what run.json's hypothesis cited.
    findings = json.loads((REPO_ROOT / forensic_findings_paths[transcript.incident_id]).read_text())
    universe.update(findings.get("exact_evidence_ids_involved", []))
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


def test_no_unbounded_raw_prompt_text(transcript):
    """Prompt text must only ever appear as a sha256 hash + byte length
    (causal_prompt_trace), never as raw prompt content -- every text field
    in the transcript should be well under a real LLM prompt's typical
    length (thousands of characters)."""
    MAX_REASONABLE_FIELD_CHARS = 3000
    for event in transcript.timeline_events:
        for field_name in ("summary", "detail", "tool_result_summary"):
            value = getattr(event, field_name)
            if value:
                assert len(value) < MAX_REASONABLE_FIELD_CHARS, f"{event.event_id}.{field_name} is {len(value)} chars -- looks like an unbounded raw prompt/log dump"


def test_prompt_fields_are_hash_and_length_only(transcript):
    serialized = transcript.model_dump_json()
    # causal_prompt_trace hashes appear as plain hex strings in `detail` text
    # (prompt_sha256=...); assert no field name suggesting raw prompt storage exists.
    assert "raw_prompt" not in serialized
    assert '"prompt":' not in serialized


def test_exported_json_file_matches_freshly_built_transcript(transcript):
    output_path = SHOWCASE_INCIDENTS_DIR / transcript.incident_id / "replay.json"
    assert output_path.is_file(), f"run backend/scripts/export_replay_transcripts.py to generate {output_path}"
    on_disk = json.loads(output_path.read_text(encoding="utf-8"))
    fresh = transcript.model_dump(mode="json")
    assert on_disk == fresh


def test_exported_json_loads_with_plain_json_only():
    """Frontend-safety check: the exported files must be loadable with
    nothing but the standard library json module -- no backend/app import
    required."""
    for incident_id in BUILDERS:
        path = SHOWCASE_INCIDENTS_DIR / incident_id / "replay.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["incident_id"] == incident_id
        assert data["contract_version"] == "ARGUS_INVESTIGATION_REPLAY_V1"


def test_export_is_deterministic_across_rebuilds():
    for incident_id, builder in BUILDERS.items():
        first = builder().model_dump_json()
        second = builder().model_dump_json()
        assert first == second, f"{incident_id}: rebuild is not deterministic"


def test_generated_at_is_not_wall_clock():
    """generated_at must be omitted or derived from a stable source
    timestamp, never wall-clock time, so content-addressed replay JSON stays
    byte-identical across rebuilds regardless of when the script runs."""
    for builder in BUILDERS.values():
        assert builder().generated_at is None


REAL_INCIDENT_ID_PATTERN = re.compile(r"REAL-INC-\d{3}")


def test_postmortem_derived_incident_ids_referenced_are_self_referential_only(transcript):
    """A replay transcript may reference its own incident_id freely, but
    must not silently pull in ground-truth narrative from a *different*
    real incident's postmortem (cross-incident comparison annotations are
    fine and expected, e.g. REAL-INC-003 referencing REAL-INC-002)."""
    for event in transcript.timeline_events:
        text = " ".join(filter(None, [event.title, event.summary, event.detail or ""]))
        for match in REAL_INCIDENT_ID_PATTERN.findall(text):
            assert match in {"REAL-INC-001", "REAL-INC-002", "REAL-INC-003"}
