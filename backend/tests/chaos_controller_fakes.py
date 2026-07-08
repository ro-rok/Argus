"""Fake Docker/provider test doubles shared by the M8.4 chaos-controller
offline test suite (test_chaos_controller_*.py). Not itself a test module --
no `test_` prefix, so pytest never collects it directly.
"""

from __future__ import annotations

from app.providers.observability.logs.base import LogEntry, LogProviderError, LogQueryResult
from app.providers.observability.metrics.base import MetricProviderError, MetricQueryResult
from chaos.controller.docker_client import ContainerInspection, ExecResult

_DEFAULT_UNIT_BY_SEMANTIC = {
    "error_rate": "percent",
    "latency": "milliseconds",
    "utilization": "percent",
    "error_count": "count",
}


class FakeDockerClient:
    """In-memory stand-in for RealDockerClient. Tracks every call in
    `self.calls` (method name first) so tests can assert exactly what was
    attempted, models `tc qdisc`/`stress-ng` state transitions so the real
    fault drivers can be exercised end to end without a real container, and
    supports injecting a failure via `raise_on[method_name] = exception`."""

    def __init__(self, *, containers: dict[str, dict] | None = None):
        self.containers: dict[str, dict] = containers or {
            "payment-service": {
                "running": True,
                "health": "healthy",
                "labels": {"argus.testbed": "true", "argus.chaos-eligible": "true"},
                "restart_policy": "unless-stopped",
            },
            "product-catalog-service": {
                "running": True,
                "health": "healthy",
                "labels": {"argus.testbed": "true", "argus.chaos-eligible": "true"},
                "restart_policy": "unless-stopped",
            },
        }
        self.netem_active: dict[str, bool] = {}
        self.stress_active: dict[str, bool] = {}
        self.calls: list[tuple] = []
        self.raise_on: dict[str, Exception] = {}

    def _maybe_raise(self, method: str) -> None:
        if method in self.raise_on:
            raise self.raise_on[method]

    def inspect(self, container: str) -> ContainerInspection:
        self.calls.append(("inspect", container))
        self._maybe_raise("inspect")
        state = self.containers[container]
        return ContainerInspection(
            name=container,
            running=state["running"],
            health=state["health"],
            labels=dict(state["labels"]),
            restart_policy=state["restart_policy"],
        )

    def kill(self, container: str, *, signal: str) -> None:
        self.calls.append(("kill", container, signal))
        self._maybe_raise("kill")
        self.containers[container]["running"] = False
        self.containers[container]["health"] = None

    def stop(self, container: str, *, timeout_seconds: int = 10) -> None:
        self.calls.append(("stop", container, timeout_seconds))
        self._maybe_raise("stop")
        self.containers[container]["running"] = False

    def start(self, container: str) -> None:
        self.calls.append(("start", container))
        self._maybe_raise("start")
        self.containers[container]["running"] = True
        self.containers[container]["health"] = "healthy"

    def set_restart_policy(self, container: str, *, policy: str) -> None:
        self.calls.append(("set_restart_policy", container, policy))
        self._maybe_raise("set_restart_policy")
        self.containers[container]["restart_policy"] = policy

    def exec_run(self, container: str, argv: list[str], *, timeout_seconds: float | None = None) -> ExecResult:
        self.calls.append(("exec_run", container, tuple(argv)))
        self._maybe_raise("exec_run")
        program = argv[0]
        if program == "tc":
            return self._handle_tc(container, argv)
        if program == "pgrep":
            active = self.stress_active.get(container, False)
            return ExecResult(exit_code=0 if active else 1, stdout="123\n" if active else "", stderr="")
        if program == "pkill":
            was_active = self.stress_active.get(container, False)
            self.stress_active[container] = False
            return ExecResult(exit_code=0 if was_active else 1, stdout="", stderr="")
        return ExecResult(exit_code=0, stdout="", stderr="")

    def _handle_tc(self, container: str, argv: list[str]) -> ExecResult:
        if len(argv) >= 3 and argv[1] == "qdisc" and argv[2] == "show":
            active = self.netem_active.get(container, False)
            stdout = (
                "qdisc netem 8001: root refcnt 2 limit 1000 delay 9000ms\n"
                if active
                else "qdisc noqueue 0: root refcnt 2\n"
            )
            return ExecResult(exit_code=0, stdout=stdout, stderr="")
        if len(argv) >= 3 and argv[1] == "qdisc" and argv[2] == "add":
            self.netem_active[container] = True
            return ExecResult(exit_code=0, stdout="", stderr="")
        if len(argv) >= 3 and argv[1] == "qdisc" and argv[2] == "del":
            was_active = self.netem_active.get(container, False)
            self.netem_active[container] = False
            if was_active:
                return ExecResult(exit_code=0, stdout="", stderr="")
            return ExecResult(exit_code=2, stdout="", stderr="Error: Cannot delete qdisc with handle of zero.")
        return ExecResult(exit_code=1, stdout="", stderr=f"unrecognized tc invocation: {argv!r}")

    def exec_detached(self, container: str, argv: list[str]) -> None:
        self.calls.append(("exec_detached", container, tuple(argv)))
        self._maybe_raise("exec_detached")
        if argv[0] == "stress-ng":
            self.stress_active[container] = True


class FakeMetricsProvider:
    """`values[(service, metric_semantic)]` is a list consumed in order (one
    entry per call to that (service, semantic) pair); the final entry
    repeats once exhausted. `raise_error`, if set, is raised on every call
    instead."""

    def __init__(
        self,
        values: dict[tuple[str, str], list[float]] | None = None,
        *,
        unit_by_semantic: dict[str, str] | None = None,
        raise_error: Exception | None = None,
    ):
        self._values = values or {}
        self._unit_by_semantic = unit_by_semantic or dict(_DEFAULT_UNIT_BY_SEMANTIC)
        self._raise_error = raise_error
        self._call_counts: dict[tuple[str, str], int] = {}
        self.calls: list[tuple[str, str]] = []

    def query_metric(
        self, *, service: str, metric_name: str, metric_semantic: str | None, window_minutes: int
    ) -> MetricQueryResult:
        key = (service, metric_semantic)
        self.calls.append(key)
        if self._raise_error is not None:
            raise self._raise_error
        sequence = self._values.get(key, [0.0])
        index = min(self._call_counts.get(key, 0), len(sequence) - 1)
        self._call_counts[key] = self._call_counts.get(key, 0) + 1
        return MetricQueryResult(
            service=service,
            metric_name=metric_name,
            metric_semantic=metric_semantic,
            unit=self._unit_by_semantic.get(metric_semantic, "percent"),
            value=sequence[index],
            window_minutes=window_minutes,
            baseline=None,
            provider_source="fake",
            query_provenance={},
        )


class RaisingMetricsProvider:
    """Always raises a MetricProviderError subclass -- for signal-gate
    provider-error handling tests."""

    def __init__(self, error: MetricProviderError):
        self._error = error
        self.calls: list[tuple[str, str]] = []

    def query_metric(self, *, service, metric_name, metric_semantic, window_minutes):
        self.calls.append((service, metric_semantic))
        raise self._error


class FakeLogProvider:
    def __init__(self, *, entries_by_service: dict[str, list[str]] | None = None, raise_error: LogProviderError | None = None):
        self._entries_by_service = entries_by_service or {}
        self._raise_error = raise_error
        self.calls: list[str] = []

    def search_logs(self, *, service, query, start_time, end_time, request_id=None, limit=50):
        self.calls.append(service)
        if self._raise_error is not None:
            raise self._raise_error
        lines = self._entries_by_service.get(service, [])
        entries = tuple(
            LogEntry(timestamp=end_time.isoformat(), service=service, message=line, request_id=None, level=None)
            for line in lines
        )
        return LogQueryResult(
            service=service, query=query, window_minutes=1, entries=entries, provider_source="fake", query_provenance={}
        )
