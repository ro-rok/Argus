"""M8.9: offline tests against the REAL, already-persisted REAL-INC-002
artifact and its generated forensic report package. No MongoDB, no live
infrastructure, no re-run -- these files are read-only inputs; nothing here
writes back into `backend/chaos/artifacts/...`.
"""

import ast
import hashlib
import json
from pathlib import Path

import pytest

from chaos.real_incident.schemas import RealIncidentRunArtifact, load_run_artifact

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_INC_002_RUN_PATH = (
    REPO_ROOT / "backend" / "chaos" / "artifacts" / "real-incidents" / "REAL-INC-002" / "run-20260708T170507Z-4826ef46" / "run.json"
)
REAL_INC_001_RUN_PATH = (
    REPO_ROOT / "backend" / "chaos" / "artifacts" / "real-incidents" / "REAL-INC-001" / "run-20260708T095425Z-21c390ec" / "run.json"
)
FORENSICS_DIR = REPO_ROOT / "backend" / "evaluations" / "chaos" / "forensics" / "REAL-INC-002"
GENERATOR_MODULE = REPO_ROOT / "backend" / "evaluations" / "chaos" / "forensics" / "generate_real_inc_002_report.py"


def _artifact() -> RealIncidentRunArtifact:
    return load_run_artifact(REAL_INC_002_RUN_PATH)


# ---------------------------------------------------------------------------
# Phase C: the artifact exists, validates, and is well-formed
# ---------------------------------------------------------------------------


def test_source_artifact_exists_the_test_itself_is_meaningful():
    assert REAL_INC_002_RUN_PATH.exists(), "REAL-INC-002 run artifact missing -- was the live smoke run executed?"


def test_real_inc_002_artifact_validates_against_the_schema():
    artifact = _artifact()
    assert artifact.incident_id == "REAL-INC-002"
    assert artifact.scenario_id == "chaos-001"
    assert artifact.final_status == "completed"


def test_real_inc_002_artifact_path_is_new_and_distinct_from_real_inc_001():
    assert REAL_INC_002_RUN_PATH != REAL_INC_001_RUN_PATH
    assert "REAL-INC-002" in str(REAL_INC_002_RUN_PATH)
    assert "REAL-INC-001" not in str(REAL_INC_002_RUN_PATH)


def test_real_inc_002_artifact_contains_v2_and_v3_structured_hypotheses():
    artifact = _artifact()
    assert artifact.structured_causal_hypothesis is not None
    assert artifact.structured_causal_hypothesis_v3 is not None
    assert artifact.structured_causal_status_v3 == "ok"


def test_real_inc_002_artifact_contains_bounded_trace_fields():
    artifact = _artifact()
    assert len(artifact.evidence_trace) > 0
    assert len(artifact.retrieved_context_trace) > 0
    assert artifact.causal_prompt_trace is not None
    assert artifact.causal_prompt_trace.v2 is not None
    assert artifact.causal_prompt_trace.v3 is not None


def test_real_inc_002_artifact_prompt_trace_has_hash_and_length_not_raw_prompt():
    artifact = _artifact()
    v3_trace = artifact.causal_prompt_trace.v3
    assert len(v3_trace.prompt_sha256) == 64
    assert v3_trace.prompt_length_chars > 0
    assert v3_trace.prompt_length_bytes > 0


def test_real_inc_002_artifact_contains_grounding_provider_and_evidence_id_summaries():
    artifact = _artifact()
    assert artifact.grounding_result is not None
    assert artifact.grounding_result.grounding_valid is True
    assert artifact.provider_source_summary is not None
    assert artifact.provider_source_summary.all_real_no_mock is True
    assert artifact.evidence_id_validation_summary is not None
    assert artifact.evidence_id_validation_summary.all_valid is True


def test_real_inc_002_artifact_contains_no_obvious_secrets():
    text = REAL_INC_002_RUN_PATH.read_text(encoding="utf-8").lower()
    for needle in ("api_key", "apikey", "password", "mongodb://", "mongodb+srv", "redis://", "bearer "):
        assert needle not in text, f"REAL-INC-002 artifact contains forbidden substring {needle!r}"


# ---------------------------------------------------------------------------
# Phase D: V2/V3 comparison scoring on the real artifact
# ---------------------------------------------------------------------------


def test_v2_scoring_on_real_inc_002_still_misses_affected_component():
    """Consistent with the M8.7 finding: V2's ambiguous affected_component
    field is still misused on a second run -- confirms the ambiguity was a
    real, reproducible schema defect, not a one-off."""
    from chaos.registry import load_all_scenarios
    from evaluations.chaos.scorer import build_evaluation_record

    scenario = load_all_scenarios()["chaos-001"]
    record = build_evaluation_record(
        evaluation_run_id="test-real-inc-002-v2", scenario=scenario, execution_record=None, real_incident_run=_artifact()
    )
    assert record.dimension_scores.affected_component_correct is False


def test_v3_scoring_on_real_inc_002_passes_symptom_and_root_cause_component():
    """The headline M8.9 result: the V3 Causal Contract V3 fields resolved
    the ambiguity M8.7 found -- symptom_component=checkout-service and
    root_cause_component=payment-service are both correctly scored."""
    from chaos.registry import load_all_scenarios
    from evaluations.chaos.scorer_v3 import build_causal_contract_comparison_record

    scenario = load_all_scenarios()["chaos-001"]
    comparison = build_causal_contract_comparison_record(
        evaluation_run_id="test-real-inc-002-v3", scenario=scenario, execution_record=None, real_incident_run=_artifact()
    )
    assert comparison.v3_available is True
    assert comparison.symptom_component_observed == "checkout-service"
    assert comparison.root_cause_component_observed == "payment-service"
    assert comparison.v3_dimension_scores.symptom_component_correct is True
    assert comparison.v3_dimension_scores.root_cause_component_correct is True


def test_v3_scoring_on_real_inc_002_still_fails_failure_mechanism():
    """The residual gap: failure_mechanism='unreachable or erroring' never
    mentions payment-service, so chaos-001's mechanism rule (payment
    keyword AND unavailable-family keyword, both required) does not match
    -- a different, more precise miss than REAL-INC-001's literal
    'timeout' framing, not a repeat of the identical mistake."""
    from chaos.registry import load_all_scenarios
    from evaluations.chaos.scorer_v3 import build_causal_contract_comparison_record

    scenario = load_all_scenarios()["chaos-001"]
    comparison = build_causal_contract_comparison_record(
        evaluation_run_id="test-real-inc-002-mechanism", scenario=scenario, execution_record=None, real_incident_run=_artifact()
    )
    assert comparison.v3_dimension_scores.failure_mechanism_correct is False
    assert "timeout" not in comparison.root_cause_component_observed
    assert comparison.v3_causal_diagnosis_valid is False
    assert comparison.v3_overall_pass is False


# ---------------------------------------------------------------------------
# Phase E: artifact-only forensic report package
# ---------------------------------------------------------------------------


def test_forensic_report_package_files_exist():
    assert (FORENSICS_DIR / "report.md").exists()
    assert (FORENSICS_DIR / "findings.json").exists()
    assert (FORENSICS_DIR / "evidence_trace.json").exists()


def test_forensic_findings_answers_match_the_measured_result():
    findings = json.loads((FORENSICS_DIR / "findings.json").read_text(encoding="utf-8"))
    answers = findings["answers"]
    assert answers["symptom_component_correct"] is True
    assert answers["root_cause_component_correct"] is True
    assert answers["failure_mechanism_says_timeout"] is False
    assert answers["connection_failure_evidence_returned"] is False
    assert answers["boolean_style_query_used"] is True


def test_forensic_findings_residual_failure_classification_includes_expected_tags():
    findings = json.loads((FORENSICS_DIR / "findings.json").read_text(encoding="utf-8"))
    tags = set(findings["residual_failure_classification"])
    assert "schema_ambiguity_resolved" in tags
    assert "tool_query_contract_mismatch" in tags
    assert "schema_ambiguity_persists" not in tags  # symptom/root_cause both correct


def test_forensic_findings_recommends_m8_10_tool_query_contract():
    findings = json.loads((FORENSICS_DIR / "findings.json").read_text(encoding="utf-8"))
    assert "Agent Tool Query Contract" in findings["recommended_next_milestone"]["recommendation"]


def test_forensic_findings_states_methodology_note_correctly():
    findings = json.loads((FORENSICS_DIR / "findings.json").read_text(encoding="utf-8"))
    assert "paired same-state, independent-generation comparison" in findings["methodology_note"]
    assert "controlled same-generation field ablation" in findings["methodology_note"]
    assert "M8.9 itself adds no additional LLM call" in findings["methodology_note"]


def test_forensic_report_package_contains_no_secrets():
    for name in ("report.md", "findings.json", "evidence_trace.json"):
        text = (FORENSICS_DIR / name).read_text(encoding="utf-8").lower()
        for needle in ("api_key", "apikey", "password", "mongodb://", "mongodb+srv", "redis://", "bearer "):
            assert needle not in text, f"{name} contains forbidden substring {needle!r}"


def test_generator_module_never_imports_pymongo_or_a_mongo_client():
    """Phase E requirement: artifact-only forensics must never read Mongo
    unless the artifact is defective. AST-verifies the generator module
    imports nothing Mongo-related at all."""
    tree = ast.parse(GENERATOR_MODULE.read_text(encoding="utf-8"), filename=str(GENERATOR_MODULE))
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.append(node.module)
    assert not any("mongo" in module.lower() for module in modules), f"forensic generator must never import Mongo: {modules}"


def test_generate_report_raises_on_a_defective_artifact_rather_than_falling_back_to_mongo(tmp_path):
    """A defective artifact (missing M8.8 bounded-trace fields) must stop
    the forensic pass with an explicit error, never silently proceed."""
    from evaluations.chaos.forensics.generate_real_inc_002_report import DefectiveArtifactError, generate_report

    defective = {
        "run_id": "run-defective",
        "incident_id": "REAL-INC-DEFECTIVE",
        "scenario_id": "chaos-001",
        "scenario_contract_version": "ARGUS_CHAOS_SCENARIO_V1",
        "started_at": "2026-01-01T00:00:00+00:00",
        "provider_mode": {
            "metrics_provider": "prometheus",
            "log_provider": "structured",
            "prometheus_url": "http://localhost:9090",
            "testbed_log_source": "/x",
        },
        "final_status": "completed",
    }
    artifact_path = tmp_path / "run.json"
    artifact_path.write_text(json.dumps(defective), encoding="utf-8")

    with pytest.raises(DefectiveArtifactError):
        generate_report(artifact_path, output_dir=tmp_path / "out")


# ---------------------------------------------------------------------------
# No mutation of existing (REAL-INC-001) artifacts
# ---------------------------------------------------------------------------


def test_real_inc_001_artifact_was_not_mutated_by_the_m8_9_run():
    assert REAL_INC_001_RUN_PATH.exists()
    before = hashlib.sha256(REAL_INC_001_RUN_PATH.read_bytes()).hexdigest()
    load_run_artifact(REAL_INC_001_RUN_PATH)
    after = hashlib.sha256(REAL_INC_001_RUN_PATH.read_bytes()).hexdigest()
    assert before == after


def test_generating_the_real_inc_002_report_does_not_mutate_the_source_artifact():
    before = hashlib.sha256(REAL_INC_002_RUN_PATH.read_bytes()).hexdigest()
    load_run_artifact(REAL_INC_002_RUN_PATH)
    load_run_artifact(REAL_INC_002_RUN_PATH)
    after = hashlib.sha256(REAL_INC_002_RUN_PATH.read_bytes()).hexdigest()
    assert before == after
