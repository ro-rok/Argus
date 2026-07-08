"""M8.4 signal gate: deterministic polling against a real MetricsProvider to
decide when a scenario's expected fault signal (WAIT_FOR_EXPECTED_SIGNAL) or
recovery signal (VERIFY_RECOVERY) has actually been observed, rather than
sleeping a fixed guess.

`_observe_signal` never raises on a provider error (an empty/ambiguous/
malformed Prometheus result while traffic hasn't caught up yet is expected
during a real run) -- it degrades to `satisfied=False` and keeps polling
until the timeout, recording every attempt as a bounded SignalObservation
so the execution record shows exactly what was seen.

Recovery is measured against `scenario.observed_alert_service` (the
`ChaosRecoverySpec` contract has no service field of its own) -- true for
all three frozen scenarios, whose recovery description always refers to the
alerting service returning to baseline, never the fault's target_service.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Callable

from app.providers.observability.metrics.base import MetricProviderError, MetricsProvider
from chaos.controller.execution_record import SignalObservation, SignalSummary
from chaos.schemas import ChaosScenario

DEFAULT_POLL_INTERVAL_SECONDS = 5.0
DEFAULT_WINDOW_MINUTES = 2

_COMPARATORS: dict[str, Callable[[float, float], bool]] = {
    "greater_than": lambda value, threshold: value > threshold,
    "greater_than_or_equal": lambda value, threshold: value >= threshold,
    "less_than": lambda value, threshold: value < threshold,
    "less_than_or_equal": lambda value, threshold: value <= threshold,
}


def compare(value: float, comparison: str, threshold: float) -> bool:
    comparator = _COMPARATORS.get(comparison)
    if comparator is None:
        raise ValueError(f"unsupported comparison operator: {comparison!r}")
    return comparator(value, threshold)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _observe_signal(
    metrics_provider: MetricsProvider,
    *,
    service: str,
    metric_semantic: str,
    comparison: str,
    threshold_value: float,
    threshold_unit: str,
    window_minutes: int,
) -> tuple[SignalObservation, bool]:
    metric_name = f"{service}.{metric_semantic}"
    try:
        result = metrics_provider.query_metric(
            service=service, metric_name=metric_name, metric_semantic=metric_semantic, window_minutes=window_minutes
        )
        satisfied = compare(result.value, comparison, threshold_value)
        return (
            SignalObservation(
                service=service,
                metric_semantic=metric_semantic,
                comparison=comparison,
                threshold_value=threshold_value,
                threshold_unit=threshold_unit,
                observed_value=result.value,
                observed_unit=result.unit,
                satisfied=satisfied,
                provider_source=result.provider_source,
                observed_at=_now_iso(),
            ),
            satisfied,
        )
    except MetricProviderError:
        return (
            SignalObservation(
                service=service,
                metric_semantic=metric_semantic,
                comparison=comparison,
                threshold_value=threshold_value,
                threshold_unit=threshold_unit,
                observed_value=None,
                observed_unit=None,
                satisfied=False,
                provider_source=None,
                observed_at=_now_iso(),
            ),
            False,
        )


def wait_for_expected_signals(
    scenario: ChaosScenario,
    metrics_provider: MetricsProvider,
    *,
    timeout_seconds: float,
    poll_interval_seconds: float = DEFAULT_POLL_INTERVAL_SECONDS,
    window_minutes: int = DEFAULT_WINDOW_MINUTES,
    sleep_fn: Callable[[float], None] = time.sleep,
    clock_fn: Callable[[], float] = time.monotonic,
) -> SignalSummary:
    start = clock_fn()
    deadline = start + timeout_seconds
    observations: list[SignalObservation] = []
    satisfied = False
    while True:
        observations = []
        satisfied = True
        for signal in scenario.expected_observable_signals:
            observation, ok = _observe_signal(
                metrics_provider,
                service=signal.observed_on_service,
                metric_semantic=signal.metric_semantic,
                comparison=signal.comparison,
                threshold_value=signal.threshold_value,
                threshold_unit=signal.threshold_unit,
                window_minutes=window_minutes,
            )
            observations.append(observation)
            satisfied = satisfied and ok
        if satisfied or clock_fn() >= deadline:
            break
        sleep_fn(poll_interval_seconds)
    return SignalSummary(
        observations=observations,
        satisfied=satisfied,
        waited_seconds=clock_fn() - start,
        timed_out=not satisfied,
    )


def wait_for_sustained_recovery(
    scenario: ChaosScenario,
    metrics_provider: MetricsProvider,
    *,
    timeout_seconds: float,
    poll_interval_seconds: float = DEFAULT_POLL_INTERVAL_SECONDS,
    window_minutes: int = DEFAULT_WINDOW_MINUTES,
    sleep_fn: Callable[[float], None] = time.sleep,
    clock_fn: Callable[[], float] = time.monotonic,
) -> SignalSummary:
    recovery = scenario.recovery_spec
    start = clock_fn()
    deadline = start + timeout_seconds
    satisfied_since: float | None = None
    observations: list[SignalObservation] = []
    satisfied = False
    while True:
        observation, ok = _observe_signal(
            metrics_provider,
            service=scenario.observed_alert_service,
            metric_semantic=recovery.recovery_metric_semantic,
            comparison=recovery.comparison,
            threshold_value=recovery.recovery_threshold_value,
            threshold_unit=recovery.recovery_threshold_unit,
            window_minutes=window_minutes,
        )
        observations.append(observation)
        now = clock_fn()
        if ok:
            if satisfied_since is None:
                satisfied_since = now
            if now - satisfied_since >= recovery.sustained_seconds:
                satisfied = True
                break
        else:
            satisfied_since = None
        if now >= deadline:
            break
        sleep_fn(poll_interval_seconds)
    return SignalSummary(
        observations=observations,
        satisfied=satisfied,
        waited_seconds=clock_fn() - start,
        timed_out=not satisfied,
    )
