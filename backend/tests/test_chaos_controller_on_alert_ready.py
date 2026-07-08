"""M8.5 offline tests for ChaosController.run()'s `on_alert_ready` hook
(backend/chaos/controller/runner.py) -- the extension point the M8.5 runner
uses to run a real ARGUS investigation while the fault is still genuinely
injected. Uses the same fake Docker/provider doubles as
test_chaos_controller_runner.py so these assertions stay consistent with
the rest of the M8.4 lifecycle test suite."""

from chaos.controller.lifecycle import LifecyclePhase
from chaos.controller.runner import ChaosController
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
    return FakeMetricsProvider({("checkout-service", "error_rate"): [45.0, 45.0, 45.0, 0.2, 0.2, 0.2, 0.2, 0.2]})


def _make_controller(docker=None, metrics_provider=None, log_provider=None) -> ChaosController:
    return ChaosController(
        docker=docker or FakeDockerClient(),
        metrics_provider=metrics_provider or _satisfied_metrics_provider(),
        log_provider=log_provider or FakeLogProvider(),
    )


def _phase_status(record, phase: LifecyclePhase):
    return next(p.status for p in record.phases if p.phase is phase)


def test_on_alert_ready_is_invoked_while_the_fault_is_still_genuinely_active(tmp_path):
    docker = FakeDockerClient()
    clock = _FakeClock()
    controller = _make_controller(docker=docker)
    scenario = SCENARIOS["chaos-001"]

    observed_running_state_during_hook = {}

    def on_alert_ready(scenario_obj, record_obj):
        observed_running_state_during_hook["payment_service_running"] = docker.containers["payment-service"]["running"]
        observed_running_state_during_hook["scenario_id"] = scenario_obj.scenario_id
        observed_running_state_during_hook["alert_ready_at_set"] = record_obj.alert_ready_at is not None

    record = controller.run(
        scenario,
        dry_run=False,
        max_duration_seconds=30,
        artifacts_dir=tmp_path,
        sleep_fn=clock.sleep,
        clock_fn=clock.monotonic,
        on_alert_ready=on_alert_ready,
    )

    assert observed_running_state_during_hook["payment_service_running"] is False  # fault still injected
    assert observed_running_state_during_hook["scenario_id"] == "chaos-001"
    assert observed_running_state_during_hook["alert_ready_at_set"] is True
    # Restoration still ran normally after the hook returned.
    assert record.restoration_status.succeeded is True
    assert docker.containers["payment-service"]["running"] is True
    assert record.final_status == "completed"


def test_on_alert_ready_is_never_invoked_during_a_dry_run(tmp_path):
    docker = FakeDockerClient()
    controller = _make_controller(docker=docker)
    scenario = SCENARIOS["chaos-001"]
    calls = []

    record = controller.run(
        scenario, dry_run=True, artifacts_dir=tmp_path, on_alert_ready=lambda s, r: calls.append((s, r))
    )

    assert calls == []
    assert record.final_status == "dry_run_completed"


def test_restoration_still_runs_when_on_alert_ready_raises(tmp_path):
    docker = FakeDockerClient()
    clock = _FakeClock()
    controller = _make_controller(docker=docker)
    scenario = SCENARIOS["chaos-001"]

    def raising_hook(scenario_obj, record_obj):
        raise RuntimeError("simulated ARGUS-side failure (e.g. API unreachable)")

    record = controller.run(
        scenario,
        dry_run=False,
        max_duration_seconds=30,
        artifacts_dir=tmp_path,
        sleep_fn=clock.sleep,
        clock_fn=clock.monotonic,
        on_alert_ready=raising_hook,
    )

    # Restoration is unconditional (`finally`) even though the hook raised.
    assert record.restoration_status.attempted is True
    assert record.restoration_status.succeeded is True
    assert docker.containers["payment-service"]["running"] is True
    assert docker.containers["payment-service"]["restart_policy"] == "unless-stopped"
    assert record.final_status == "failed"
    assert "unknown_error" in record.safe_error_classifications


def test_no_hook_provided_behaves_exactly_like_m8_4(tmp_path):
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
    assert record.restoration_status.succeeded is True
