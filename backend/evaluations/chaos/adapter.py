"""M8.6: wires `evaluations.chaos.loader`'s typed artifact objects into
`evaluations.chaos.scorer.build_evaluation_record()` -- the one place that
turns a scenario_id plus optional on-disk M8.4/M8.5 artifact paths into a
typed `ChaosEvaluationRecord`.

Read-only: never reruns a chaos experiment or ARGUS investigation, and never
writes anywhere -- see `evaluations.chaos.report` for persistence.
"""

from __future__ import annotations

from pathlib import Path

from evaluations.chaos.loader import (
    load_execution_record_from_path,
    load_real_incident_run_from_path,
    load_scenario_by_id,
)
from evaluations.chaos.schemas import ChaosCausalContractComparisonRecord, ChaosEvaluationRecord
from evaluations.chaos.scorer import build_evaluation_record
from evaluations.chaos.scorer_v3 import build_causal_contract_comparison_record


def _load_inputs(*, scenario_id: str, execution_record_path: Path | None, real_incident_run_path: Path | None):
    scenario = load_scenario_by_id(scenario_id)
    execution_record = load_execution_record_from_path(execution_record_path) if execution_record_path else None
    real_incident_run = load_real_incident_run_from_path(real_incident_run_path) if real_incident_run_path else None

    source_artifact_paths: dict[str, str] = {}
    if execution_record_path is not None:
        source_artifact_paths["execution_record"] = str(execution_record_path)
    if real_incident_run_path is not None:
        source_artifact_paths["real_incident_run"] = str(real_incident_run_path)

    return scenario, execution_record, real_incident_run, source_artifact_paths


def evaluate_scenario_run(
    *,
    evaluation_run_id: str,
    scenario_id: str,
    execution_record_path: Path | None = None,
    real_incident_run_path: Path | None = None,
) -> ChaosEvaluationRecord:
    scenario, execution_record, real_incident_run, source_artifact_paths = _load_inputs(
        scenario_id=scenario_id, execution_record_path=execution_record_path, real_incident_run_path=real_incident_run_path
    )
    return build_evaluation_record(
        evaluation_run_id=evaluation_run_id,
        scenario=scenario,
        execution_record=execution_record,
        real_incident_run=real_incident_run,
        source_artifact_paths=source_artifact_paths,
    )


def evaluate_scenario_run_with_v3_comparison(
    *,
    evaluation_run_id: str,
    scenario_id: str,
    execution_record_path: Path | None = None,
    real_incident_run_path: Path | None = None,
) -> ChaosCausalContractComparisonRecord:
    """M8.9: additive sibling of `evaluate_scenario_run()` -- scores the
    SAME inputs under both the frozen V2 evaluator and the additive V3
    evaluator (`evaluations.chaos.scorer_v3`), side by side. Never calls or
    modifies `evaluate_scenario_run()` itself."""
    scenario, execution_record, real_incident_run, source_artifact_paths = _load_inputs(
        scenario_id=scenario_id, execution_record_path=execution_record_path, real_incident_run_path=real_incident_run_path
    )
    return build_causal_contract_comparison_record(
        evaluation_run_id=evaluation_run_id,
        scenario=scenario,
        execution_record=execution_record,
        real_incident_run=real_incident_run,
        source_artifact_paths=source_artifact_paths,
    )
