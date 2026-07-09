"""M9.6 offline tests: proves the repaired chaos-002/chaos-003
expected_observable_signals are reachable under fault-like readings and NOT
satisfied by healthy-baseline-like readings, using the real, committed
scenario objects (chaos.registry.load_all_scenarios()) driven through the
real, unmodified chaos.controller.signal_gate against a fake, fast-clock
MetricsProvider -- mirroring test_chaos_controller_signal_gate.py's existing
pattern. Values below are taken from this milestone's own live
characterization run against the real testbed (see docs/progress-notes.md's
M9.6 entry and each scenario YAML's inline provenance comments), not
invented."""

from chaos.controller.signal_gate import wait_for_expected_signals, wait_for_sustained_recovery
from chaos.registry import load_all_scenarios
from tests.chaos_controller_fakes import FakeMetricsProvider

SCENARIOS = load_all_scenarios()


class _FakeClock:
    def __init__(self, start: float = 0.0):
        self.now = start
        self.sleep_calls: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.sleep_calls.append(seconds)
        self.now += seconds

    def monotonic(self) -> float:
        return self.now


# ---------------------------------------------------------------------------
# chaos-002: old blocker documented (still frozen/unmodified) + new signal
# reachability
# ---------------------------------------------------------------------------


def test_chaos_002_old_8000ms_threshold_no_longer_the_active_signal():
    """The historical blocker (>=8000ms overall latency) is preserved
    verbatim in chaos.real_incident.guard.RESOLVED_SCENARIO_BLOCKERS (see
    test_real_incident_guard_m9_6_resolution.py) but is no longer the ACTIVE
    threshold on the scenario itself."""
    scenario = SCENARIOS["chaos-002"]
    thresholds = {s.threshold_value for s in scenario.expected_observable_signals}
    assert 8000.0 not in thresholds


def test_chaos_002_healthy_baseline_does_not_satisfy_the_new_signals():
    scenario = SCENARIOS["chaos-002"]
    # Real measured healthy baseline: ~25-30ms latency, ~0% error rate.
    provider = FakeMetricsProvider(
        {
            ("checkout-service", "latency"): [27.0],
            ("checkout-service", "error_rate"): [0.0],
        }
    )
    clock = _FakeClock()
    summary = wait_for_expected_signals(scenario, provider, timeout_seconds=1, poll_interval_seconds=1, sleep_fn=clock.sleep, clock_fn=clock.monotonic)
    assert summary.satisfied is False


def test_chaos_002_real_fault_trajectory_satisfies_both_signals():
    scenario = SCENARIOS["chaos-002"]
    # Real measured live trajectory (this milestone's characterization run,
    # sampled every 5s): latency and error_rate both climb steadily and
    # cross this scenario's thresholds together by ~t=90-100s.
    provider = FakeMetricsProvider(
        {
            ("checkout-service", "latency"): [27, 49, 94, 119, 143, 171, 199, 253, 285, 316, 353, 391, 455, 502, 547, 595, 654, 736, 804],
            ("checkout-service", "error_rate"): [0, 0.7, 2.2, 3.1, 3.9, 4.8, 5.8, 7.6, 8.7, 9.7, 11.0, 12.3, 14.4, 16.0, 17.5, 19.2, 21.1, 23.9, 26.2],
        }
    )
    clock = _FakeClock()
    summary = wait_for_expected_signals(
        scenario, provider, timeout_seconds=200, poll_interval_seconds=5, sleep_fn=clock.sleep, clock_fn=clock.monotonic
    )
    assert summary.satisfied is True
    assert summary.timed_out is False


def test_chaos_002_recovery_signal_reachable_from_measured_decay():
    scenario = SCENARIOS["chaos-002"]
    provider = FakeMetricsProvider({("checkout-service", "latency"): [557, 512, 442, 400, 364, 330, 270, 242, 213, 185, 157, 109, 86, 80, 75]})
    clock = _FakeClock()
    summary = wait_for_sustained_recovery(
        scenario, provider, timeout_seconds=120, poll_interval_seconds=5, sleep_fn=clock.sleep, clock_fn=clock.monotonic
    )
    assert summary.satisfied is True


# ---------------------------------------------------------------------------
# chaos-003: old blocker documented + new signal reachability
# ---------------------------------------------------------------------------


def test_chaos_003_old_1500ms_threshold_no_longer_the_active_signal():
    scenario = SCENARIOS["chaos-003"]
    thresholds = {s.threshold_value for s in scenario.expected_observable_signals}
    assert 1500.0 not in thresholds


def test_chaos_003_healthy_baseline_does_not_satisfy_the_new_signal():
    """Real measured: fully unloaded baseline ~1ms, and even with the
    supplemental load profile's own concurrency running but NO CPU-pressure
    fault, latency only reaches ~35ms -- comfortably below this scenario's
    threshold either way."""
    scenario = SCENARIOS["chaos-003"]
    provider = FakeMetricsProvider({("product-catalog-service", "latency"): [1.0]})
    clock = _FakeClock()
    summary = wait_for_expected_signals(scenario, provider, timeout_seconds=1, poll_interval_seconds=1, sleep_fn=clock.sleep, clock_fn=clock.monotonic)
    assert summary.satisfied is False

    load_only_provider = FakeMetricsProvider({("product-catalog-service", "latency"): [35.0]})
    summary_load_only = wait_for_expected_signals(
        scenario, load_only_provider, timeout_seconds=1, poll_interval_seconds=1, sleep_fn=clock.sleep, clock_fn=clock.monotonic
    )
    assert summary_load_only.satisfied is False


def test_chaos_003_real_fault_trajectory_satisfies_the_signal():
    scenario = SCENARIOS["chaos-003"]
    # Real measured live trajectory (concurrency=40 supplemental load +
    # CPU-pressure fault): latency climbs from ~40ms to a steady state of
    # ~68-72ms within ~15-20s.
    provider = FakeMetricsProvider({("product-catalog-service", "latency"): [40.8, 65.6, 70.8, 68.2, 72.6, 70.3, 69.7]})
    clock = _FakeClock()
    summary = wait_for_expected_signals(
        scenario, provider, timeout_seconds=60, poll_interval_seconds=5, sleep_fn=clock.sleep, clock_fn=clock.monotonic
    )
    assert summary.satisfied is True
    assert summary.timed_out is False


def test_chaos_003_recovery_signal_reachable_after_fault_and_amplifier_stop():
    scenario = SCENARIOS["chaos-003"]
    provider = FakeMetricsProvider({("product-catalog-service", "latency"): [41.5, 41.7, 41.3, 42.0, 1.0, 1.0, 1.0]})
    clock = _FakeClock()
    summary = wait_for_sustained_recovery(
        scenario, provider, timeout_seconds=60, poll_interval_seconds=5, sleep_fn=clock.sleep, clock_fn=clock.monotonic
    )
    assert summary.satisfied is True
