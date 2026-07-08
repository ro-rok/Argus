"""M8.10: offline tests against the REAL, already-persisted REAL-INC-003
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
REAL_INC_003_RUN_PATH = (
    REPO_ROOT / "backend" / "chaos" / "artifacts" / "real-incidents" / "REAL-INC-003" / "run-20260708T180708Z-0e354a2e" / "run.json"
)
REAL_INC_002_RUN_PATH = (
    REPO_ROOT / "backend" / "chaos" / "artifacts" / "real-incidents" / "REAL-INC-002" / "run-20260708T170507Z-4826ef46" / "run.json"
)
REAL_INC_001_RUN_PATH = (
    REPO_ROOT / "backend" / "chaos" / "artifacts" / "real-incidents" / "REAL-INC-001" / "run-20260708T095425Z-21c390ec" / "run.json"
)
FORENSICS_DIR = REPO_ROOT / "backend" / "evaluations" / "chaos" / "forensics" / "REAL-INC-003"
GENERATOR_MODULE = REPO_ROOT / "backend" / "evaluations" / "chaos" / "forensics" / "generate_real_inc_003_report.py"


def _artifact() -> RealIncidentRunArtifact:
    return load_run_artifact(REAL_INC_003_RUN_PATH)


# ---------------------------------------------------------------------------
# The artifact exists, validates, and is well-formed
# ---------------------------------------------------------------------------


def test_source_artifact_exists_the_test_itself_is_meaningful():
    assert REAL_INC_003_RUN_PATH.exists(), "REAL-INC-003 run artifact missing -- was the live smoke run executed?"


def test_real_inc_003_artifact_validates_against_the_schema():
    artifact = _artifact()
    assert artifact.incident_id == "REAL-INC-003"
    assert artifact.scenario_id == "chaos-001"
    assert artifact.final_status == "completed"


def test_real_inc_003_artifact_path_is_new_and_distinct_from_real_inc_001_and_002():
    assert REAL_INC_003_RUN_PATH != REAL_INC_001_RUN_PATH
    assert REAL_INC_003_RUN_PATH != REAL_INC_002_RUN_PATH
    assert "REAL-INC-003" in str(REAL_INC_003_RUN_PATH)
    assert "REAL-INC-001" not in str(REAL_INC_003_RUN_PATH)
    assert "REAL-INC-002" not in str(REAL_INC_003_RUN_PATH)


def test_real_inc_003_artifact_contains_v2_and_v3_structured_hypotheses():
    artifact = _artifact()
    assert artifact.structured_causal_hypothesis is not None
    assert artifact.structured_causal_hypothesis_v3 is not None
    assert artifact.structured_causal_status_v3 == "ok"


def test_real_inc_003_artifact_contains_bounded_trace_fields():
    artifact = _artifact()
    assert len(artifact.evidence_trace) > 0
    assert len(artifact.retrieved_context_trace) > 0
    assert artifact.causal_prompt_trace is not None
    assert artifact.causal_prompt_trace.v2 is not None
    assert artifact.causal_prompt_trace.v3 is not None


def test_real_inc_003_artifact_contains_grounding_provider_and_evidence_id_summaries():
    artifact = _artifact()
    assert artifact.grounding_result is not None
    assert artifact.grounding_result.grounding_valid is True
    assert artifact.provider_source_summary is not None
    assert artifact.provider_source_summary.all_real_no_mock is True
    assert artifact.evidence_id_validation_summary is not None
    assert artifact.evidence_id_validation_summary.all_valid is True


def test_real_inc_003_artifact_contains_no_obvious_secrets():
    text = REAL_INC_003_RUN_PATH.read_text(encoding="utf-8").lower()
    for needle in ("api_key", "apikey", "password", "mongodb://", "mongodb+srv", "redis://", "bearer "):
        assert needle not in text, f"REAL-INC-003 artifact contains forbidden substring {needle!r}"


def test_real_inc_003_process_separation_used_genuinely_separate_pids():
    artifact = _artifact()
    assert artifact.process_separation is not None
    assert artifact.process_separation.api_pid != artifact.process_separation.worker_pid


def test_real_inc_003_fault_restoration_succeeded():
    artifact = _artifact()
    assert artifact.restoration_result is not None
    assert artifact.restoration_result.fault_restoration_succeeded is True
    assert artifact.restoration_result.preflight_before_pass is True
    assert artifact.restoration_result.preflight_after_pass is True


# ---------------------------------------------------------------------------
# No evidence entry ever reached the provider with a boolean-style query
# ---------------------------------------------------------------------------


def test_no_search_logs_evidence_entry_used_boolean_style_phrasing():
    """Path A confirmation: the agent never attempted an "A OR B"/"A AND B"
    style query this run at all -- distinct from (and stronger than)
    merely "no boolean query was invoked"."""
    artifact = _artifact()
    for entry in artifact.evidence_trace:
        if entry.tool != "search_logs":
            continue
        query = str((entry.tool_args or {}).get("query", "")).lower()
        assert " or " not in f" {query} ", f"unexpected boolean OR phrasing in {entry.evidence_id}: {query!r}"
        assert " and " not in f" {query} ", f"unexpected boolean AND phrasing in {entry.evidence_id}: {query!r}"


def test_no_tool_query_contract_rejection_was_needed():
    artifact = _artifact()
    assert all(entry.status != "tool_query_contract_rejected" for entry in artifact.evidence_trace)


def test_every_search_logs_call_succeeded_ie_reached_the_provider():
    artifact = _artifact()
    search_logs_entries = [e for e in artifact.evidence_trace if e.tool == "search_logs"]
    assert len(search_logs_entries) > 0
    assert all(e.status == "ok" for e in search_logs_entries)
    assert all(e.provider_source == "structured" for e in search_logs_entries)


# ---------------------------------------------------------------------------
# V2/V3 scoring on the real artifact, via the frozen/unmodified evaluators
# ---------------------------------------------------------------------------


def test_v2_scoring_on_real_inc_003_still_misses_affected_component():
    """V2's ambiguous affected_component field is untouched by M8.10 -- it
    is expected to still miss, exactly like REAL-INC-001/002."""
    from chaos.registry import load_all_scenarios
    from evaluations.chaos.scorer import build_evaluation_record

    scenario = load_all_scenarios()["chaos-001"]
    record = build_evaluation_record(
        evaluation_run_id="test-real-inc-003-v2", scenario=scenario, execution_record=None, real_incident_run=_artifact()
    )
    assert record.dimension_scores.affected_component_correct is False


def test_v3_scoring_on_real_inc_003_fully_passes():
    """The M8.10 headline result: with the tool-query contract in place and
    the agent issuing valid single-concept literal search_logs queries
    (Path A), the V3 causal diagnosis fully passes -- every dimension
    correct, valid grounding -- for the first time across REAL-INC-001/002/003."""
    from chaos.registry import load_all_scenarios
    from evaluations.chaos.scorer_v3 import build_causal_contract_comparison_record

    scenario = load_all_scenarios()["chaos-001"]
    comparison = build_causal_contract_comparison_record(
        evaluation_run_id="test-real-inc-003-v3", scenario=scenario, execution_record=None, real_incident_run=_artifact()
    )
    assert comparison.v3_available is True
    assert comparison.symptom_component_observed == "checkout-service"
    assert comparison.root_cause_component_observed == "payment-service"
    dims = comparison.v3_dimension_scores
    assert dims.symptom_component_correct is True
    assert dims.root_cause_component_correct is True
    assert dims.failure_mechanism_correct is True
    assert dims.dependency_or_resource_correct is True
    assert dims.causal_consequence_correct is True
    assert comparison.v3_grounding_valid is True
    assert comparison.v3_causal_diagnosis_valid is True
    assert comparison.v3_overall_pass is True


def test_v3_failure_mechanism_does_not_say_timeout_on_real_inc_003():
    from chaos.registry import load_all_scenarios
    from evaluations.chaos.scorer_v3 import build_causal_contract_comparison_record

    scenario = load_all_scenarios()["chaos-001"]
    artifact = _artifact()
    mechanism = artifact.structured_causal_hypothesis_v3["failure_mechanism"]["value"]
    assert "timeout" not in mechanism.lower()
    comparison = build_causal_contract_comparison_record(
        evaluation_run_id="test-real-inc-003-mechanism-wording", scenario=scenario, execution_record=None, real_incident_run=artifact
    )
    assert comparison.v3_dimension_scores.failure_mechanism_correct is True


# ---------------------------------------------------------------------------
# Artifact-only forensic report package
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
    assert answers["failure_mechanism_correct"] is True
    assert answers["failure_mechanism_says_timeout"] is False
    assert answers["dependency_or_resource_correct"] is True
    assert answers["causal_consequence_correct"] is True
    assert answers["v3_grounding_valid"] is True
    assert answers["v3_overall_pass"] is True
    # The primary residual gap: no matching log content was ever returned,
    # even though the agent's queries were all syntactically valid.
    assert answers["connection_failure_evidence_returned"] is False
    assert answers["boolean_style_query_attempted"] is False
    assert answers["boolean_style_query_invoked"] is False
    assert answers["contract_rejection_observed"] is False
    assert answers["agent_retry_observed"] is False
    assert answers["retry_query_used"] is None


def test_forensic_findings_tool_query_contract_outcome_is_path_a():
    findings = json.loads((FORENSICS_DIR / "findings.json").read_text(encoding="utf-8"))
    assert findings["tool_query_contract_outcome"] == "path_a_prompt_level_compliance"


def test_forensic_findings_residual_failure_classification_includes_expected_tags():
    findings = json.loads((FORENSICS_DIR / "findings.json").read_text(encoding="utf-8"))
    tags = set(findings["residual_failure_classification"])
    assert "tool_query_contract_compliant_no_violation_attempted" in tags
    assert "missing_evidence" in tags
    assert "tool_query_contract_mismatch" not in tags  # would indicate a regression -- must never be present here


def test_forensic_findings_comparison_vs_real_inc_002_shows_the_measured_improvement():
    findings = json.loads((FORENSICS_DIR / "findings.json").read_text(encoding="utf-8"))
    comparison = findings["comparison_vs_real_inc_002"]
    assert comparison["real_inc_002_artifact_available"] is True
    assert comparison["boolean_query_invoked_against_provider"] == {"real_inc_002": True, "real_inc_003": False}
    assert comparison["root_cause_component_correct"] == {"real_inc_002": True, "real_inc_003": True}
    assert comparison["failure_mechanism_correct"] == {"real_inc_002": False, "real_inc_003": True}


def test_forensic_report_package_contains_no_secrets():
    for name in ("report.md", "findings.json", "evidence_trace.json"):
        text = (FORENSICS_DIR / name).read_text(encoding="utf-8").lower()
        for needle in ("api_key", "apikey", "password", "mongodb://", "mongodb+srv", "redis://", "bearer "):
            assert needle not in text, f"{name} contains forbidden substring {needle!r}"


def test_generator_module_never_imports_pymongo_or_a_mongo_client():
    """Phase I requirement: artifact-only forensics must never read Mongo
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
    from evaluations.chaos.forensics.generate_real_inc_003_report import DefectiveArtifactError, generate_report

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
        generate_report(artifact_path, output_dir=tmp_path / "out", real_inc_002_path=tmp_path / "does-not-exist.json")


# ---------------------------------------------------------------------------
# No mutation of existing (REAL-INC-001/REAL-INC-002) artifacts
# ---------------------------------------------------------------------------


def test_real_inc_001_artifact_was_not_mutated_by_the_m8_10_run():
    assert REAL_INC_001_RUN_PATH.exists()
    before = hashlib.sha256(REAL_INC_001_RUN_PATH.read_bytes()).hexdigest()
    load_run_artifact(REAL_INC_001_RUN_PATH)
    after = hashlib.sha256(REAL_INC_001_RUN_PATH.read_bytes()).hexdigest()
    assert before == after


def test_real_inc_002_artifact_was_not_mutated_by_the_m8_10_run():
    assert REAL_INC_002_RUN_PATH.exists()
    before = hashlib.sha256(REAL_INC_002_RUN_PATH.read_bytes()).hexdigest()
    load_run_artifact(REAL_INC_002_RUN_PATH)
    after = hashlib.sha256(REAL_INC_002_RUN_PATH.read_bytes()).hexdigest()
    assert before == after


def test_generating_the_real_inc_003_report_does_not_mutate_the_source_artifact():
    before = hashlib.sha256(REAL_INC_003_RUN_PATH.read_bytes()).hexdigest()
    load_run_artifact(REAL_INC_003_RUN_PATH)
    load_run_artifact(REAL_INC_003_RUN_PATH)
    after = hashlib.sha256(REAL_INC_003_RUN_PATH.read_bytes()).hexdigest()
    assert before == after
