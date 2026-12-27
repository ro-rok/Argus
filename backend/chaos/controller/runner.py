"""M8.4: ChaosController -- orchestrates one full scenario lifecycle run.

`run()` never raises to its caller: every exception is caught, classified,
and folded into the returned ExecutionRecord's `final_status`/
`safe_error_classifications` instead. Restoration is unconditional
(`finally`) once PREPARE has passed and `dry_run` is False, regardless of
which later phase failed -- this is the concrete implementation of "restore
in finally," verified directly by backend/tests/test_chaos_controller_runner.py
using a fake DockerClient whose `inject()`/signal-wait raises.

`dry_run=True` makes zero Docker calls of any kind (not even a read-only
`docker inspect`) -- only in-memory safety validation and scenario
projection run, so "dry-run does not mutate containers" is true by
construction, not by convention.

M8.5 addition: an optional `on_alert_ready` callback, invoked with
`(scenario, record)` immediately after MARK_ALERT_READY succeeds and before
RESTORE -- the only extension point that runs while the fault is genuinely
still live. It never affects the restore-in-finally guarantee: it executes
inside the same inner `try` block RESTORE's `finally` wraps, so a raising
hook is still followed by RESTORE and is classified like any other run
exception. Nothing in this module calls out to the ARGUS API/worker/graph
itself -- `on_alert_ready` is caller-supplied, keeping `chaos.controller`
free of any dependency on `app.agent`/`app.api` (see
test_chaos_controller_isolation.py).
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from app.providers.observability.logs.base import LogProvider, LogProviderError
from app.providers.observability.metrics.base import MetricsProvider
from chaos.controller.docker_client import DockerClient, DockerClientError
from chaos.controller import execution_record as execution_records
from chaos.controller.execution_record import (
    ExecutionRecord,
    FaultActionStatus,
    LogExcerpt,
    PhaseRecord,
    RestorationStatus,
    save_execution_record,
)
from chaos.controller.faults import FaultDriverError, get_driver
from chaos.controller.lifecycle import LIFECYCLE_ORDER, LifecyclePhase, PhaseStatus
from chaos.controller.load_amplifier import BoundedConcurrentLoadAmplifier
from chaos.controller.providers import build_load_amplifier_base_url
from chaos.controller.safety import (
    UnsafeChaosTargetError,
    UnsupportedChaosActionError,
    assert_target_container_is_safe,
    assert_testbed_label_present,
)
from chaos.controller.signal_gate import DEFAULT_WINDOW_MINUTES, wait_for_expected_signals, wait_for_sustained_recovery
from chaos.registry import load_all_scenarios
from chaos.schemas import ChaosScenario, to_agent_visible_alert

DEFAULT_EXPECTED_SIGNAL_TIMEOUT_SECONDS = 90.0
#: Added to the signal window and the sustain period when no explicit recovery
#: timeout is given.
RECOVERY_TIMEOUT_MARGIN_SECONDS = 60.0


def default_recovery_timeout_seconds(scenario: ChaosScenario) -> float:
    """Recovery is read from a windowed rate, so errors stay visible for a full
    window after the fault is removed and only then can the sustain period
    start. A fixed 150s was shorter than 120s + 60s, so chaos-001 could never
    be seen to recover."""
    return DEFAULT_WINDOW_MINUTES * 60 + scenario.recovery_spec.sustained_seconds + RECOVERY_TIMEOUT_MARGIN_SECONDS
DEFAULT_POLL_INTERVAL_SECONDS = 5.0
LOG_EXCERPT_WINDOW_MINUTES = 5


class UnknownScenarioIdError(KeyError):
    """Raised when a caller requests a scenario_id absent from the frozen
    M8.1 registry -- checked before a ChaosController is ever invoked."""


def resolve_scenario(scenario_id: str, *, scenarios: dict[str, ChaosScenario] | None = None) -> ChaosScenario:
    registry = scenarios if scenarios is not None else load_all_scenarios()
    scenario = registry.get(scenario_id)
    if scenario is None:
        raise UnknownScenarioIdError(f"unknown scenario_id {scenario_id!r} (known: {sorted(registry)})")
    return scenario


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def generate_execution_id(scenario_id: str) -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{scenario_id}-{timestamp}-{uuid.uuid4().hex[:8]}"


def _classify_exception(exc: BaseException) -> str:
    if isinstance(exc, UnsafeChaosTargetError):
        return "unsafe_target_rejected"
    if isinstance(exc, UnsupportedChaosActionError):
        return "unsupported_action_rejected"
    if isinstance(exc, (DockerClientError, FaultDriverError)):
        return "docker_command_failed"
    return "unknown_error"


class ChaosController:
    def __init__(self, *, docker: DockerClient, metrics_provider: MetricsProvider, log_provider: LogProvider):
        self._docker = docker
        self._metrics_provider = metrics_provider
        self._log_provider = log_provider

    def run(
        self,
        scenario: ChaosScenario,
        *,
        dry_run: bool,
        max_duration_seconds: int | None = None,
        execution_id: str | None = None,
        expected_signal_timeout_seconds: float | None = None,
        recovery_timeout_seconds: float | None = None,
        poll_interval_seconds: float = DEFAULT_POLL_INTERVAL_SECONDS,
        artifacts_dir: Path | None = None,
        persist: bool = True,
        sleep_fn=time.sleep,
        clock_fn=time.monotonic,
        on_alert_ready: Callable[[ChaosScenario, ExecutionRecord], None] | None = None,
    ) -> ExecutionRecord:
        effective_max_duration = (
            scenario.max_duration_seconds
            if max_duration_seconds is None
            else min(max_duration_seconds, scenario.max_duration_seconds)
        )
        record = ExecutionRecord(
            execution_id=execution_id or generate_execution_id(scenario.scenario_id),
            scenario_id=scenario.scenario_id,
            scenario_contract_version=scenario.contract_version,
            target_service=scenario.target_service,
            observed_alert_service=scenario.observed_alert_service,
            fault_type=scenario.fault_type,
            dry_run=dry_run,
            max_duration_seconds=effective_max_duration,
            started_at=_now_iso(),
            ground_truth_causal_dimensions=scenario.ground_truth_causal_dimensions.model_dump(),
            injection_spec_summary=scenario.injection_spec.model_dump(),
            agent_visible_alert=to_agent_visible_alert(scenario).model_dump(),
            phases=[PhaseRecord(phase=phase, status=PhaseStatus.PENDING) for phase in LIFECYCLE_ORDER],
        )

        def _set_phase(phase: LifecyclePhase, status: PhaseStatus, detail: str | None = None) -> None:
            for phase_record in record.phases:
                if phase_record.phase is phase:
                    if status is PhaseStatus.RUNNING:
                        phase_record.started_at = _now_iso()
                    if status in (PhaseStatus.SUCCEEDED, PhaseStatus.FAILED, PhaseStatus.SKIPPED):
                        phase_record.ended_at = _now_iso()
                    phase_record.status = status
                    if detail is not None:
                        phase_record.detail = detail
                    return

        driver = get_driver(scenario.fault_type)
        start_clock = clock_fn()
        run_failed = False
        restoration_status: RestorationStatus | None = None
        load_amplifier: BoundedConcurrentLoadAmplifier | None = None

        try:
            try:
                _set_phase(LifecyclePhase.PREPARE, PhaseStatus.RUNNING)
                assert_target_container_is_safe(
                    scenario.target_service, scenario_safety_allowlist=scenario.safety_allowlisted_services
                )
                if dry_run:
                    _set_phase(LifecyclePhase.PREPARE, PhaseStatus.SUCCEEDED, "dry-run: safety checks only, no Docker calls")
                else:
                    inspection = self._docker.inspect(scenario.target_service)
                    assert_testbed_label_present(scenario.target_service, inspection.labels)
                    cleaned = False
                    if driver.detect_active(self._docker, scenario):
                        driver.cleanup_active(self._docker, scenario)
                        cleaned = True
                    record.cleanup_succeeded = True
                    _set_phase(LifecyclePhase.PREPARE, PhaseStatus.SUCCEEDED, f"preexisting_fault_cleaned={cleaned}")

                _set_phase(LifecyclePhase.VERIFY_HEALTHY_BASELINE, PhaseStatus.RUNNING)
                if dry_run:
                    _set_phase(LifecyclePhase.VERIFY_HEALTHY_BASELINE, PhaseStatus.SKIPPED, "dry-run")
                else:
                    inspection = self._docker.inspect(scenario.target_service)
                    healthy = inspection.running and inspection.health in (None, "healthy")
                    if not healthy:
                        record.safe_error_classifications.append("baseline_unhealthy")
                        _set_phase(
                            LifecyclePhase.VERIFY_HEALTHY_BASELINE,
                            PhaseStatus.FAILED,
                            f"running={inspection.running} health={inspection.health}",
                        )
                        raise RuntimeError("target container is not healthy before fault injection")
                    _set_phase(LifecyclePhase.VERIFY_HEALTHY_BASELINE, PhaseStatus.SUCCEEDED)

                _set_phase(LifecyclePhase.START_LOAD, PhaseStatus.RUNNING)
                if not dry_run and scenario.supplemental_load_profile is not None:
                    profile = scenario.supplemental_load_profile
                    load_amplifier = BoundedConcurrentLoadAmplifier(
                        base_url=build_load_amplifier_base_url(scenario.target_service),
                        path=profile.target_path,
                        concurrency=profile.concurrency,
                        duration_seconds=float(effective_max_duration),
                        request_timeout_seconds=profile.request_timeout_seconds,
                    )
                    load_amplifier.start()
                    _set_phase(
                        LifecyclePhase.START_LOAD,
                        PhaseStatus.SUCCEEDED,
                        f"load-generator runs continuously as part of the M8.2 compose stack (not managed by this "
                        f"controller); additionally started a bounded supplemental_load_profile "
                        f"(concurrency={profile.concurrency}) against {scenario.target_service}",
                    )
                else:
                    _set_phase(
                        LifecyclePhase.START_LOAD,
                        PhaseStatus.SUCCEEDED,
                        "load-generator runs continuously as part of the M8.2 compose stack; not managed by this controller",
                    )

                _set_phase(LifecyclePhase.CAPTURE_BASELINE_SIGNALS, PhaseStatus.RUNNING)
                if dry_run:
                    _set_phase(LifecyclePhase.CAPTURE_BASELINE_SIGNALS, PhaseStatus.SKIPPED, "dry-run")
                else:
                    record.baseline_signal_summary = wait_for_expected_signals(
                        scenario, self._metrics_provider, timeout_seconds=0.0, sleep_fn=sleep_fn, clock_fn=clock_fn
                    )
                    _set_phase(LifecyclePhase.CAPTURE_BASELINE_SIGNALS, PhaseStatus.SUCCEEDED)

                _set_phase(LifecyclePhase.INJECT_FAULT, PhaseStatus.RUNNING)
                fault_action_status = FaultActionStatus(fault_type=scenario.fault_type, action="inject")
                if dry_run:
                    record.fault_action_status = fault_action_status
                    _set_phase(LifecyclePhase.INJECT_FAULT, PhaseStatus.SKIPPED, "dry-run: fault not actually injected")
                else:
                    fault_action_status.attempted = True
                    try:
                        driver.inject(self._docker, scenario)
                    except Exception:
                        fault_action_status.succeeded = False
                        fault_action_status.error_classification = "docker_command_failed"
                        record.fault_action_status = fault_action_status
                        record.safe_error_classifications.append("docker_command_failed")
                        _set_phase(LifecyclePhase.INJECT_FAULT, PhaseStatus.FAILED, "fault injection failed")
                        raise
                    fault_action_status.succeeded = True
                    record.fault_action_status = fault_action_status
                    record.fault_injected_at = _now_iso()
                    _set_phase(LifecyclePhase.INJECT_FAULT, PhaseStatus.SUCCEEDED)

                _set_phase(LifecyclePhase.WAIT_FOR_EXPECTED_SIGNAL, PhaseStatus.RUNNING)
                if dry_run:
                    _set_phase(LifecyclePhase.WAIT_FOR_EXPECTED_SIGNAL, PhaseStatus.SKIPPED, "dry-run")
                else:
                    elapsed = clock_fn() - start_clock
                    remaining_budget = max(1.0, effective_max_duration - elapsed)
                    wait_timeout = (
                        min(expected_signal_timeout_seconds, remaining_budget)
                        if expected_signal_timeout_seconds is not None
                        else min(DEFAULT_EXPECTED_SIGNAL_TIMEOUT_SECONDS, remaining_budget)
                    )
                    summary = wait_for_expected_signals(
                        scenario,
                        self._metrics_provider,
                        timeout_seconds=wait_timeout,
                        poll_interval_seconds=poll_interval_seconds,
                        sleep_fn=sleep_fn,
                        clock_fn=clock_fn,
                    )
                    record.fault_signal_summary = summary
                    if summary.timed_out:
                        record.safe_error_classifications.append("timeout_waiting_for_expected_signal")
                        _set_phase(
                            LifecyclePhase.WAIT_FOR_EXPECTED_SIGNAL,
                            PhaseStatus.FAILED,
                            "expected signal not observed before timeout",
                        )
                        run_failed = True
                    else:
                        _set_phase(LifecyclePhase.WAIT_FOR_EXPECTED_SIGNAL, PhaseStatus.SUCCEEDED)

                _set_phase(LifecyclePhase.MARK_ALERT_READY, PhaseStatus.RUNNING)
                if dry_run:
                    _set_phase(LifecyclePhase.MARK_ALERT_READY, PhaseStatus.SKIPPED, "dry-run")
                else:
                    record.alert_ready_at = _now_iso()
                    _set_phase(
                        LifecyclePhase.MARK_ALERT_READY,
                        PhaseStatus.SUCCEEDED,
                        "on_alert_ready hook invoked" if on_alert_ready is not None else "no on_alert_ready hook provided",
                    )
                    # M8.5: an optional extension point invoked while the fault
                    # is still live, between MARK_ALERT_READY and RESTORE --
                    # the only place a caller can run a real ARGUS
                    # investigation (or anything else) against the actual
                    # injected fault before it is automatically reverted.
                    # RESTORE below still always runs from this `finally`
                    # block regardless of whether this hook raises, exactly
                    # like every other exception in this method.
                    if on_alert_ready is not None:
                        on_alert_ready(scenario, record)
            finally:
                if load_amplifier is not None:
                    load_amplifier.stop()
                    record.supplemental_load_summary = load_amplifier.summary()
                _set_phase(LifecyclePhase.RESTORE, PhaseStatus.RUNNING)
                restoration_status = RestorationStatus()
                if dry_run:
                    _set_phase(LifecyclePhase.RESTORE, PhaseStatus.SKIPPED, "dry-run")
                else:
                    restoration_status.attempted = True
                    try:
                        driver.restore(self._docker, scenario)
                        record.fault_removed_at = _now_iso()
                        restoration_status.succeeded = True
                        _set_phase(LifecyclePhase.RESTORE, PhaseStatus.SUCCEEDED)
                    except Exception:
                        restoration_status.succeeded = False
                        restoration_status.error_classification = "docker_command_failed"
                        record.safe_error_classifications.append("docker_command_failed")
                        _set_phase(LifecyclePhase.RESTORE, PhaseStatus.FAILED, "restore failed")
                record.restoration_status = restoration_status
        except Exception as exc:
            run_failed = True
            classification = _classify_exception(exc)
            if classification not in record.safe_error_classifications:
                record.safe_error_classifications.append(classification)

        _set_phase(LifecyclePhase.VERIFY_RECOVERY, PhaseStatus.RUNNING)
        restore_ok = restoration_status is not None and restoration_status.succeeded
        if dry_run:
            _set_phase(LifecyclePhase.VERIFY_RECOVERY, PhaseStatus.SKIPPED, "dry-run")
        elif not restore_ok:
            _set_phase(LifecyclePhase.VERIFY_RECOVERY, PhaseStatus.SKIPPED, "restoration did not succeed; nothing to verify")
        else:
            recovery_summary = wait_for_sustained_recovery(
                scenario,
                self._metrics_provider,
                timeout_seconds=recovery_timeout_seconds or default_recovery_timeout_seconds(scenario),
                poll_interval_seconds=poll_interval_seconds,
                sleep_fn=sleep_fn,
                clock_fn=clock_fn,
            )
            record.recovery_signal_summary = recovery_summary
            if recovery_summary.timed_out:
                record.safe_error_classifications.append("timeout_waiting_for_recovery")
                _set_phase(LifecyclePhase.VERIFY_RECOVERY, PhaseStatus.FAILED, "recovery not observed before timeout")
                run_failed = True
            else:
                _set_phase(LifecyclePhase.VERIFY_RECOVERY, PhaseStatus.SUCCEEDED)

        if not dry_run:
            record.log_excerpts = self._capture_log_excerpts(scenario)

        _set_phase(LifecyclePhase.COMPLETE, PhaseStatus.RUNNING)
        record.completed_at = _now_iso()
        record.final_status = "dry_run_completed" if dry_run else ("failed" if run_failed else "completed")
        _set_phase(
            LifecyclePhase.COMPLETE,
            PhaseStatus.FAILED if (run_failed and not dry_run) else PhaseStatus.SUCCEEDED,
        )

        if persist:
            save_execution_record(record, artifacts_dir=artifacts_dir or execution_records.ARTIFACTS_DIR)
        return record

    def _capture_log_excerpts(self, scenario: ChaosScenario) -> list[LogExcerpt]:
        excerpts: list[LogExcerpt] = []
        end_time = datetime.now(timezone.utc).replace(tzinfo=None)
        start_time = end_time - timedelta(minutes=LOG_EXCERPT_WINDOW_MINUTES)
        for service in dict.fromkeys([scenario.target_service, scenario.observed_alert_service]):
            try:
                result = self._log_provider.search_logs(service=service, query="", start_time=start_time, end_time=end_time)
            except LogProviderError:
                continue
            excerpts.append(LogExcerpt.bounded(service, [entry.message for entry in result.entries]))
        return excerpts
