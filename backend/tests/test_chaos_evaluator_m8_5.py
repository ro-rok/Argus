"""M8.6 offline tests against the REAL, already-persisted M8.5 artifacts on
disk (chaos-001 ExecutionRecord + REAL-INC-001 RealIncidentRunArtifact) --
no live infrastructure, no re-run. Confirms the evaluator reproduces the
honest M8.5 finding: infrastructure passed, evidence pipeline passed,
causal diagnosis did not pass.

These files are read-only inputs; nothing in this test suite writes back
into `backend/chaos/artifacts/...`.
"""

from pathlib import Path

from chaos.registry import load_all_scenarios

from evaluations.chaos.loader import load_execution_record_from_path, load_real_incident_run_from_path
from evaluations.chaos.scorer import build_evaluation_record

REPO_ROOT = Path(__file__).resolve().parents[2]
EXECUTION_RECORD_PATH = REPO_ROOT / "backend" / "chaos" / "artifacts" / "chaos-001-20260708T095509Z-2d83d865" / "execution.json"
REAL_INCIDENT_RUN_PATH = (
    REPO_ROOT
    / "backend"
    / "chaos"
    / "artifacts"
    / "real-incidents"
    / "REAL-INC-001"
    / "run-20260708T095425Z-21c390ec"
    / "run.json"
)


def _build_m8_5_record():
    scenario = load_all_scenarios()["chaos-001"]
    execution_record = load_execution_record_from_path(EXECUTION_RECORD_PATH)
    real_incident_run = load_real_incident_run_from_path(REAL_INCIDENT_RUN_PATH)
    return build_evaluation_record(
        evaluation_run_id="test-m8-5-fixture-run",
        scenario=scenario,
        execution_record=execution_record,
        real_incident_run=real_incident_run,
        source_artifact_paths={
            "execution_record": str(EXECUTION_RECORD_PATH),
            "real_incident_run": str(REAL_INCIDENT_RUN_PATH),
        },
    )


def test_source_artifacts_exist_the_test_itself_is_meaningful():
    assert EXECUTION_RECORD_PATH.exists(), "M8.5 execution record fixture missing"
    assert REAL_INCIDENT_RUN_PATH.exists(), "M8.5 real incident run fixture missing"


def test_m8_5_chaos_001_scores_infrastructure_valid_true():
    record = _build_m8_5_record()
    assert record.infrastructure_valid is True


def test_m8_5_chaos_001_scores_evidence_pipeline_valid_true():
    record = _build_m8_5_record()
    assert record.evidence_pipeline_valid is True


def test_m8_5_chaos_001_scores_causal_diagnosis_valid_false():
    record = _build_m8_5_record()
    assert record.causal_diagnosis_valid is False


def test_m8_5_chaos_001_overall_pass_is_false():
    record = _build_m8_5_record()
    assert record.overall_real_incident_pass is False


def test_m8_5_chaos_001_dimension_breakdown_matches_the_honest_finding():
    record = _build_m8_5_record()
    dims = record.dimension_scores
    # payment-service named correctly as the dependency, checkout-service
    # error-rate consequence named correctly -- but the affected component
    # and failure mechanism were both missed (see ROADMAP.md M8.5 entry).
    assert dims.affected_component_correct is False
    assert dims.failure_mechanism_correct is False
    assert dims.dependency_or_resource_correct is True
    assert dims.causal_consequence_correct is True
    assert dims.grounding_valid is True
    assert dims.evidence_ids_valid is True
    assert dims.real_provider_evidence_present is True
    assert dims.alert_contamination_absent is True
    assert dims.chaos_restored is True
    assert dims.testbed_recovered is True


def test_m8_5_chaos_001_failure_taxonomy_includes_the_expected_categories():
    record = _build_m8_5_record()
    expected = {
        "affected_component_miss",
        "failure_mechanism_miss",
        "dependency_match",
        "consequence_match",
        "grounding_passed",
        "real_provider_evidence_passed",
    }
    assert expected <= set(record.failure_taxonomy)


def test_m8_5_chaos_001_recovery_poll_timeout_is_classified_precisely_not_generically():
    """The underlying chaos ExecutionRecord's own final_status is "failed"
    solely because of its post-restore sustained-recovery polling window --
    restoration succeeded and the independent post-run preflight passed 8/8.
    The evaluator must report the precise classification, not the generic
    chaos_execution_failed the M8.5 run.json artifact itself still carries
    (that artifact predates the M8.5.1 classification refinement and is
    never mutated)."""
    record = _build_m8_5_record()
    assert "chaos_recovery_poll_timeout" in record.failure_taxonomy
    assert "chaos_execution_failed" not in record.failure_taxonomy


def test_m8_5_source_artifacts_were_not_mutated_by_running_the_evaluator():
    import hashlib

    before = hashlib.sha256(REAL_INCIDENT_RUN_PATH.read_bytes()).hexdigest()
    _build_m8_5_record()
    after = hashlib.sha256(REAL_INCIDENT_RUN_PATH.read_bytes()).hexdigest()
    assert before == after

    before_exec = hashlib.sha256(EXECUTION_RECORD_PATH.read_bytes()).hexdigest()
    _build_m8_5_record()
    after_exec = hashlib.sha256(EXECUTION_RECORD_PATH.read_bytes()).hexdigest()
    assert before_exec == after_exec
