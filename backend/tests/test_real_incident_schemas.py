"""M8.5 offline tests for the persisted real-incident run artifact schema:
strict extra-field rejection, API/worker process-separation enforcement,
and a save/load round trip."""

import pytest
from pydantic import ValidationError

from chaos.real_incident.schemas import (
    ARGUS_REAL_INCIDENT_RUN_V1,
    ProcessSeparation,
    ProviderMode,
    RealIncidentRunArtifact,
    load_run_artifact,
    save_run_artifact,
)

MINIMAL_PROVIDER_MODE = ProviderMode(
    metrics_provider="prometheus",
    log_provider="structured",
    prometheus_url="http://localhost:9090",
    testbed_log_source="/testbed",
)


def _minimal_artifact(**overrides) -> RealIncidentRunArtifact:
    fields = {
        "run_id": "run-20260708T000000Z-abcd1234",
        "incident_id": "REAL-INC-001",
        "scenario_id": "chaos-001",
        "scenario_contract_version": "ARGUS_CHAOS_SCENARIO_V1",
        "started_at": "2026-07-08T00:00:00+00:00",
        "provider_mode": MINIMAL_PROVIDER_MODE,
        "final_status": "completed",
    }
    fields.update(overrides)
    return RealIncidentRunArtifact(**fields)


def test_contract_version_is_pinned():
    artifact = _minimal_artifact()
    assert artifact.contract_version == ARGUS_REAL_INCIDENT_RUN_V1


def test_extra_top_level_field_is_rejected():
    with pytest.raises(ValidationError):
        RealIncidentRunArtifact(
            run_id="run-x",
            incident_id="REAL-INC-001",
            scenario_id="chaos-001",
            scenario_contract_version="ARGUS_CHAOS_SCENARIO_V1",
            started_at="2026-07-08T00:00:00+00:00",
            provider_mode=MINIMAL_PROVIDER_MODE,
            final_status="completed",
            some_unexpected_field="should never be accepted",
        )


def test_process_separation_requires_genuinely_distinct_pids():
    with pytest.raises(ValidationError):
        ProcessSeparation(api_pid=1234, worker_pid=1234)


def test_process_separation_accepts_distinct_pids():
    separation = ProcessSeparation(api_pid=1234, worker_pid=5678)
    assert separation.api_pid != separation.worker_pid


def test_process_separation_is_recorded_on_the_artifact():
    artifact = _minimal_artifact(process_separation=ProcessSeparation(api_pid=100, worker_pid=200))
    assert artifact.process_separation.api_pid == 100
    assert artifact.process_separation.worker_pid == 200


def test_unknown_safe_error_classification_is_rejected():
    with pytest.raises(ValidationError):
        _minimal_artifact(safe_error_classifications=["not_a_real_classification"])


def test_save_and_load_round_trip(tmp_path):
    artifact = _minimal_artifact(process_separation=ProcessSeparation(api_pid=111, worker_pid=222))
    path = save_run_artifact(artifact, artifacts_dir=tmp_path)
    assert path.exists()
    loaded = load_run_artifact(path)
    assert loaded == artifact
