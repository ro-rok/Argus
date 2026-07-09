"""M8.4: typed, persisted execution record for one chaos-controller run.

This is a controller-owned artifact -- ground_truth_causal_dimensions and
fault/injection internals are allowed to appear here (see chaos/README.md's
"Who sees what" table: the chaos controller has full access to a
ChaosScenario). `agent_visible_alert` is the one field that documents what
*would* be safe to expose on an agent-visible path -- it is always built via
the frozen `chaos.schemas.to_agent_visible_alert()` projection, never
hand-assembled here, and it never appears anywhere in this repo. M8.4 does
not submit an ARGUS alert; this field exists purely so tests can prove the
projection stays structurally clean of ground truth.

No secrets: bounded log excerpts are truncated (see MAX_LOG_LINES_PER_
EXCERPT / MAX_LOG_LINE_LENGTH) and every string field on this model is
either a fixed enum value, a scenario field already frozen in
`backend/chaos/scenarios/*.yaml` (not a secret), or a short, code-controlled
error classification -- never a raw exception message, environment
variable, or credential.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from chaos.controller.lifecycle import LifecyclePhase, PhaseStatus

ARGUS_CHAOS_EXECUTION_RECORD_V1 = "ARGUS_CHAOS_EXECUTION_RECORD_V1"

ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "artifacts"

MAX_LOG_LINES_PER_EXCERPT = 20
MAX_LOG_LINE_LENGTH = 500

ErrorClassification = Literal[
    "docker_command_failed",
    "docker_command_refused",
    "unsafe_target_rejected",
    "unsupported_action_rejected",
    "unknown_scenario_rejected",
    "timeout_waiting_for_expected_signal",
    "timeout_waiting_for_recovery",
    "provider_error",
    "baseline_unhealthy",
    "duplicate_active_fault_cleanup_failed",
    "unknown_error",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PhaseRecord(StrictModel):
    phase: LifecyclePhase
    status: PhaseStatus
    started_at: str | None = None
    ended_at: str | None = None
    detail: str | None = None


class SignalObservation(StrictModel):
    service: str
    metric_semantic: str
    comparison: str
    threshold_value: float
    threshold_unit: str
    observed_value: float | None
    observed_unit: str | None
    satisfied: bool
    provider_source: str | None = None
    observed_at: str


class SignalSummary(StrictModel):
    observations: list[SignalObservation] = Field(default_factory=list)
    satisfied: bool
    waited_seconds: float
    timed_out: bool


class FaultActionStatus(StrictModel):
    fault_type: str
    action: str
    attempted: bool = False
    succeeded: bool = False
    error_classification: ErrorClassification | None = None


class RestorationStatus(StrictModel):
    attempted: bool = False
    succeeded: bool = False
    error_classification: ErrorClassification | None = None


class LogExcerpt(StrictModel):
    service: str
    lines: list[str] = Field(default_factory=list)

    @staticmethod
    def bounded(service: str, lines: list[str]) -> "LogExcerpt":
        truncated = [line[:MAX_LOG_LINE_LENGTH] for line in lines[:MAX_LOG_LINES_PER_EXCERPT]]
        return LogExcerpt(service=service, lines=truncated)


class ExecutionRecord(StrictModel):
    contract_version: Literal[ARGUS_CHAOS_EXECUTION_RECORD_V1] = ARGUS_CHAOS_EXECUTION_RECORD_V1
    execution_id: str
    scenario_id: str
    scenario_contract_version: str
    target_service: str
    observed_alert_service: str
    fault_type: str
    dry_run: bool
    max_duration_seconds: int

    started_at: str
    fault_injected_at: str | None = None
    alert_ready_at: str | None = None
    fault_removed_at: str | None = None
    completed_at: str | None = None

    phases: list[PhaseRecord] = Field(default_factory=list)

    baseline_signal_summary: SignalSummary | None = None
    fault_signal_summary: SignalSummary | None = None
    recovery_signal_summary: SignalSummary | None = None

    fault_action_status: FaultActionStatus | None = None
    restoration_status: RestorationStatus | None = None
    cleanup_succeeded: bool | None = None

    # M9.6: set only when the scenario declares a supplemental_load_profile
    # (chaos.controller.load_amplifier) -- None for every scenario that
    # doesn't (chaos-001/002 are unaffected). Request/error counts only,
    # never response bodies.
    supplemental_load_summary: dict | None = None

    log_excerpts: list[LogExcerpt] = Field(default_factory=list)
    safe_error_classifications: list[ErrorClassification] = Field(default_factory=list)

    # Controller-owned ground truth -- never agent-visible. See module
    # docstring and test_chaos_controller_execution_record.py.
    ground_truth_causal_dimensions: dict = Field(default_factory=dict)
    injection_spec_summary: dict = Field(default_factory=dict)

    # Always produced via chaos.schemas.to_agent_visible_alert() -- see
    # module docstring. Never used to actually alert anything in M8.4.
    agent_visible_alert: dict = Field(default_factory=dict)

    final_status: Literal["completed", "failed", "dry_run_completed"] = "failed"


def execution_artifact_path(execution_id: str, *, artifacts_dir: Path = ARTIFACTS_DIR) -> Path:
    return artifacts_dir / execution_id / "execution.json"


def save_execution_record(record: ExecutionRecord, *, artifacts_dir: Path = ARTIFACTS_DIR) -> Path:
    path = execution_artifact_path(record.execution_id, artifacts_dir=artifacts_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record.model_dump(mode="json"), indent=2, sort_keys=True), encoding="utf-8")
    return path


def load_execution_record(path: Path) -> ExecutionRecord:
    data = json.loads(path.read_text(encoding="utf-8"))
    return ExecutionRecord(**data)
