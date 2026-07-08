"""M8.4 offline tests: signal-gate polling logic against fake providers,
using a fake clock so no test actually sleeps."""

from app.providers.observability.metrics.base import MetricProviderEmptyResultError
from chaos.controller.signal_gate import compare, wait_for_expected_signals, wait_for_sustained_recovery
from chaos.registry import load_all_scenarios
from tests.chaos_controller_fakes import FakeMetricsProvider, RaisingMetricsProvider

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


def test_compare_operators():
    assert compare(5.0, "greater_than", 4.0) is True
    assert compare(5.0, "greater_than", 5.0) is False
    assert compare(5.0, "greater_than_or_equal", 5.0) is True
    assert compare(4.0, "less_than", 5.0) is True
    assert compare(5.0, "less_than_or_equal", 5.0) is True


def test_wait_for_expected_signals_succeeds_on_first_poll():
    scenario = SCENARIOS["chaos-001"]  # checkout-service error_rate >= 20.0 percent
    provider = FakeMetricsProvider({("checkout-service", "error_rate"): [45.0]})
    clock = _FakeClock()

    summary = wait_for_expected_signals(
        scenario, provider, timeout_seconds=30, poll_interval_seconds=5, sleep_fn=clock.sleep, clock_fn=clock.monotonic
    )

    assert summary.satisfied is True
    assert summary.timed_out is False
    assert clock.sleep_calls == []
    assert summary.observations[0].observed_value == 45.0


def test_wait_for_expected_signals_polls_until_satisfied():
    scenario = SCENARIOS["chaos-001"]
    # Below threshold for two polls, then satisfies it.
    provider = FakeMetricsProvider({("checkout-service", "error_rate"): [2.0, 5.0, 30.0]})
    clock = _FakeClock()

    summary = wait_for_expected_signals(
        scenario, provider, timeout_seconds=100, poll_interval_seconds=5, sleep_fn=clock.sleep, clock_fn=clock.monotonic
    )

    assert summary.satisfied is True
    assert len(clock.sleep_calls) == 2
    assert len(provider.calls) == 3


def test_wait_for_expected_signals_times_out():
    scenario = SCENARIOS["chaos-001"]
    provider = FakeMetricsProvider({("checkout-service", "error_rate"): [1.0]})  # never satisfies >= 20.0
    clock = _FakeClock()

    summary = wait_for_expected_signals(
        scenario, provider, timeout_seconds=17, poll_interval_seconds=5, sleep_fn=clock.sleep, clock_fn=clock.monotonic
    )

    assert summary.satisfied is False
    assert summary.timed_out is True
    assert clock.now >= 17


def test_wait_for_expected_signals_treats_provider_error_as_unsatisfied_and_keeps_polling():
    scenario = SCENARIOS["chaos-001"]
    provider = RaisingMetricsProvider(MetricProviderEmptyResultError("no data yet"))
    clock = _FakeClock()

    summary = wait_for_expected_signals(
        scenario, provider, timeout_seconds=12, poll_interval_seconds=5, sleep_fn=clock.sleep, clock_fn=clock.monotonic
    )

    assert summary.satisfied is False
    assert summary.timed_out is True
    assert summary.observations[0].observed_value is None
    assert len(provider.calls) >= 2


def test_wait_for_sustained_recovery_requires_the_full_sustained_window():
    scenario = SCENARIOS["chaos-001"]  # recovery: error_rate <= 1.0 percent for 60s
    provider = FakeMetricsProvider({("checkout-service", "error_rate"): [0.5, 0.5, 0.5, 0.5]})
    clock = _FakeClock()

    summary = wait_for_sustained_recovery(
        scenario, provider, timeout_seconds=120, poll_interval_seconds=20, sleep_fn=clock.sleep, clock_fn=clock.monotonic
    )

    assert summary.satisfied is True
    # 60s sustained_seconds at 20s polling: needs to observe satisfied at
    # t=0, 20, 40, and confirm at 60 -> at least 3 observations.
    assert len(summary.observations) >= 3


def test_wait_for_sustained_recovery_resets_on_a_single_bad_reading():
    scenario = SCENARIOS["chaos-001"]
    # satisfied, satisfied, then a spike breaks the sustain window, then
    # satisfied again but not for long enough before timeout.
    provider = FakeMetricsProvider({("checkout-service", "error_rate"): [0.5, 0.5, 5.0, 0.5, 0.5]})
    clock = _FakeClock()

    summary = wait_for_sustained_recovery(
        scenario, provider, timeout_seconds=90, poll_interval_seconds=20, sleep_fn=clock.sleep, clock_fn=clock.monotonic
    )

    assert summary.satisfied is False
    assert summary.timed_out is True


def test_wait_for_sustained_recovery_times_out_when_never_satisfied():
    scenario = SCENARIOS["chaos-001"]
    provider = FakeMetricsProvider({("checkout-service", "error_rate"): [50.0]})
    clock = _FakeClock()

    summary = wait_for_sustained_recovery(
        scenario, provider, timeout_seconds=25, poll_interval_seconds=10, sleep_fn=clock.sleep, clock_fn=clock.monotonic
    )

    assert summary.satisfied is False
    assert summary.timed_out is True
