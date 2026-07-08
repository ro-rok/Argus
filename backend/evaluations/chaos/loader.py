"""M8.6: thin, read-only loaders for the artifacts the general chaos
evaluator consumes -- M8.1 `ChaosScenario` YAML (via `chaos.registry`), M8.4
`ExecutionRecord` JSON (via `chaos.controller.execution_record`), and M8.5
`RealIncidentRunArtifact` JSON (via `chaos.real_incident.schemas`).

Never writes to, mutates, or re-derives any of these -- only reads and
returns the already-validated typed objects those modules construct.
"""

from __future__ import annotations

from pathlib import Path

from chaos.controller.execution_record import ExecutionRecord, load_execution_record
from chaos.real_incident.schemas import RealIncidentRunArtifact, load_run_artifact
from chaos.registry import load_all_scenarios
from chaos.schemas import ChaosScenario


def load_scenario_by_id(scenario_id: str) -> ChaosScenario:
    scenarios = load_all_scenarios()
    if scenario_id not in scenarios:
        raise KeyError(f"unknown scenario_id {scenario_id!r} -- not found under chaos/scenarios/")
    return scenarios[scenario_id]


def load_execution_record_from_path(path: Path) -> ExecutionRecord:
    return load_execution_record(path)


def load_real_incident_run_from_path(path: Path) -> RealIncidentRunArtifact:
    return load_run_artifact(path)
