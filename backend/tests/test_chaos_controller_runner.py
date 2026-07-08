"""M8.4 offline tests for ChaosController.run() -- the full lifecycle
orchestration, against fake Docker/provider clients and a fake clock so
nothing here sleeps in real wall time or touches a real container."""

import pytest

from chaos.controller.docker_client import DockerCommandFailedError
from chaos.controller.execution_record import execution_artifact_path
from chaos.controller.lifecycle import LifecyclePhase, PhaseStatus
from chaos.controller.runner import ChaosController, UnknownScenarioIdError, resolve_scenario
from chaos.registry import load_all_scenarios
from tests.chaos_controller_fakes import FakeDockerClient, FakeLogProvider, FakeMetricsProvider

SCENARIOS = load_all_scenarios()


class _FakeClock:
    def __init__(self, start: float = 0.0):
        self.now = start

    def sleep(self, seconds: float) -> None:
        self.now += seconds

    def monotonic(self) -> float:
        return self.now


def _satisfied_metrics_provider() -> FakeMetricsProvider:
    """Every signal this controller could ask for is immediately satisfied
    -- both the chaos-001 fault signal (checkout-service error_rate >= 20)
    and its recovery signal (checkout-service error_rate <= 1)."""
    return FakeMetricsProvider(
        {
            ("checkout-service", "error_rate"): [45.0, 45.0, 45.0, 0.2, 0.2, 0.2, 0.2, 0.2],
        }
    )


def _make_controller(docker=None, metrics_provider=None, log_provider=None) -> ChaosController:
    return ChaosController(
        docker=docker or FakeDockerClient(),
        metrics_provider=metrics_provider or _satisfied_metrics_provider(),
        log_provider=log_provider or FakeLogProvider(),
    )


def _phase_status(record, phase: LifecyclePhase) -> PhaseStatus:
    return next(p.status for p in record.phases if p.phase is phase)


# ---------------------------------------------------------------------------
# Unknown scenario rejection
# ---------------------------------------------------------------------------


def test_resolve_scenario_rejects_unknown_id():
    with pytest.raises(UnknownScenarioIdError):
        resolve_scenario("chaos-999", scenarios=SCENARIOS)


def test_resolve_scenario_returns_known_scenario():
    assert resolve_scenario("chaos-001", scenarios=SCENARIOS).scenario_id == "chaos-001"


# ---------------------------------------------------------------------------
# Dry-run: zero Docker calls, zero mutation
# ---------------------------------------------------------------------------


def test_dry_run_makes_zero_docker_calls(tmp_path):
    docker = FakeDockerClient()
    controller = _make_controller(docker=docker)
    scenario = SCENARIOS["chaos-001"]
    initial_state = {name: dict(state) for name, state in docker.containers.items()}

    record = controller.run(scenario, dry_run=True, artifacts_dir=tmp_path)

    assert docker.calls == []
    assert docker.containers == initial_state
    assert record.final_status == "dry_run_completed"
    assert record.fault_action_status.attempted is False
    assert _phase_status(record, LifecyclePhase.INJECT_FAULT) is PhaseStatus.SKIPPED
    assert _phase_status(record, LifecyclePhase.RESTORE) is PhaseStatus.SKIPPED


def test_dry_run_rejects_unsafe_scenario_without_any_docker_call(tmp_path):
    docker = FakeDockerClient()
    controller = _make_controller(docker=docker)
    scenario = SCENARIOS["chaos-001"].model_copy(update={"target_service": "checkout-service"})

    record = controller.run(scenario, dry_run=True, artifacts_dir=tmp_path)

    assert docker.calls == []
    assert record.final_status == "dry_run_completed"
    assert "unsafe_target_rejected" in record.safe_error_classifications


# ---------------------------------------------------------------------------
# Restore always runs: success, exception, timeout
# ---------------------------------------------------------------------------


def test_restore_runs_on_success(tmp_path):
    docker = FakeDockerClient()
    clock = _FakeClock()
    controller = _make_controller(docker=docker)
    scenario = SCENARIOS["chaos-001"]

    record = controller.run(
        scenario,
        dry_run=False,
        max_duration_seconds=30,
        artifacts_dir=tmp_path,
        sleep_fn=clock.sleep,
        clock_fn=clock.monotonic,
    )

    assert record.final_status == "completed"
    assert record.restoration_status.attempted is True
    assert record.restoration_status.succeeded is True
    assert docker.containers["payment-service"]["running"] is True
    assert docker.containers["payment-service"]["restart_policy"] == "unless-stopped"
    assert record.fault_injected_at is not None
    assert record.fault_removed_at is not None
    assert execution_artifact_path(record.execution_id, artifacts_dir=tmp_path).exists()


def test_restore_runs_when_injection_raises(tmp_path):
    docker = FakeDockerClient()
    docker.raise_on["kill"] = DockerCommandFailedError("simulated docker kill failure")
    clock = _FakeClock()
    controller = _make_controller(docker=docker)
    scenario = SCENARIOS["chaos-001"]

    record = controller.run(
        scenario,
        dry_run=False,
        max_duration_seconds=30,
        artifacts_dir=tmp_path,
        sleep_fn=clock.sleep,
        clock_fn=clock.monotonic,
    )

    assert record.final_status == "failed"
    assert record.fault_action_status.succeeded is False
    # kill() raised before ever flipping the fake container to "stopped",
    # so restore() has nothing to `start` -- but it must still run and put
    # the restart policy back, proving the `finally` block executed.
    assert record.restoration_status.attempted is True
    assert record.restoration_status.succeeded is True
    assert ("set_restart_policy", "payment-service", "unless-stopped") in docker.calls


def test_restore_runs_when_unexpected_exception_raised_by_docker_inspect(tmp_path):
    docker = FakeDockerClient()
    docker.raise_on["inspect"] = RuntimeError("boom")
    controller = _make_controller(docker=docker)
    scenario = SCENARIOS["chaos-001"]

    record = controller.run(scenario, dry_run=False, max_duration_seconds=30, artifacts_dir=tmp_path)

    assert record.final_status == "failed"
    # PREPARE's docker.inspect() raised before injection ever happened, but
    # RESTORE must still be attempted (idempotent-safe even though nothing
    # was actually injected).
    assert record.restoration_status is not None
    assert record.restoration_status.attempted is True


def test_timeout_waiting_for_expected_signal_still_causes_restoration(tmp_path):
    docker = FakeDockerClient()
    # error_rate never reaches the chaos-001 threshold (>= 20) -- the wait
    # will time out, but restoration must still run.
    metrics_provider = FakeMetricsProvider({("checkout-service", "error_rate"): [1.0]})
    clock = _FakeClock()
    controller = _make_controller(docker=docker, metrics_provider=metrics_provider)
    scenario = SCENARIOS["chaos-001"]

    record = controller.run(
        scenario,
        dry_run=False,
        max_duration_seconds=30,
        expected_signal_timeout_seconds=12,
        poll_interval_seconds=5,
        artifacts_dir=tmp_path,
        sleep_fn=clock.sleep,
        clock_fn=clock.monotonic,
    )

    assert record.fault_signal_summary.timed_out is True
    assert "timeout_waiting_for_expected_signal" in record.safe_error_classifications
    assert record.restoration_status.attempted is True
    assert record.restoration_status.succeeded is True
    assert docker.containers["payment-service"]["running"] is True
    assert record.final_status == "failed"


# ---------------------------------------------------------------------------
# Duplicate active fault cleanup
# ---------------------------------------------------------------------------


def test_prepare_cleans_up_a_preexisting_active_fault_before_injecting(tmp_path):
    docker = FakeDockerClient()
    docker.containers["payment-service"]["running"] = False  # simulates a leftover fault from a crashed prior run
    clock = _FakeClock()
    controller = _make_controller(docker=docker)
    scenario = SCENARIOS["chaos-001"]

    record = controller.run(
        scenario,
        dry_run=False,
        max_duration_seconds=30,
        artifacts_dir=tmp_path,
        sleep_fn=clock.sleep,
        clock_fn=clock.monotonic,
    )

    assert record.cleanup_succeeded is True
    assert "preexisting_fault_cleaned=True" in next(
        p.detail for p in record.phases if p.phase is LifecyclePhase.PREPARE
    )
    assert record.final_status == "completed"


# ---------------------------------------------------------------------------
# Unsafe target / testbed-label enforcement inside a real (non-dry) run
# ---------------------------------------------------------------------------


def test_missing_testbed_label_aborts_before_injection(tmp_path):
    docker = FakeDockerClient()
    docker.containers["payment-service"]["labels"] = {}  # no argus.testbed label
    controller = _make_controller(docker=docker)
    scenario = SCENARIOS["chaos-001"]

    record = controller.run(scenario, dry_run=False, max_duration_seconds=30, artifacts_dir=tmp_path)

    assert record.final_status == "failed"
    assert "unsafe_target_rejected" in record.safe_error_classifications
    assert not any(call[0] == "kill" for call in docker.calls)


def test_unhealthy_baseline_aborts_before_injection(tmp_path):
    docker = FakeDockerClient()
    docker.containers["payment-service"]["health"] = "unhealthy"
    controller = _make_controller(docker=docker)
    scenario = SCENARIOS["chaos-001"]

    record = controller.run(scenario, dry_run=False, max_duration_seconds=30, artifacts_dir=tmp_path)

    assert record.final_status == "failed"
    assert "baseline_unhealthy" in record.safe_error_classifications
    assert not any(call[0] == "kill" for call in docker.calls)
    # RESTORE still runs (idempotent-safe) even though nothing was injected.
    assert record.restoration_status.attempted is True
