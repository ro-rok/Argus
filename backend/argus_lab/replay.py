"""Providers that answer the agent's tools from a stored experiment.

The same query against the same bundle always returns the same result. Nothing
after `observed_until` exists, and the only baseline offered is telemetry from
before the queried window.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from app.agent.investigation.run_context import RunContext
from app.domain.metrics import CANONICAL_UNIT_BY_SEMANTIC
from app.providers.observability.logs.base import DEFAULT_LOG_RESULT_LIMIT, LogQueryResult
from app.providers.observability.logs.recent import select_log_entries
from app.providers.observability.metrics.base import (
    MetricProviderEmptyResultError,
    MetricQueryResult,
    UnsupportedMetricSemanticError,
)
from argus_lab.bundle import AgentView, format_time

PROVIDER_SOURCE = "experiment_replay"


def aggregate(semantic: str, series: dict, indexes: list[int]) -> float | None:
    """One value over the given steps, or `None` when they hold no data."""
    if semantic == "utilization":
        values = [series["value"][i] for i in indexes if series["value"][i] is not None]
        return sum(values) / len(values) if values else None
    requests = sum(series["requests"][i] or 0 for i in indexes)
    if semantic == "error_count":
        if all(series["requests"][i] is None for i in indexes):
            return None
        return float(sum(series["errors"][i] or 0 for i in indexes))
    if requests <= 0:
        return None
    if semantic == "error_rate":
        return 100.0 * sum(series["errors"][i] or 0 for i in indexes) / requests
    return sum(series["duration_ms"][i] or 0 for i in indexes) / requests


class ExperimentMetricsProvider:
    def __init__(self, view: AgentView):
        self._view = view

    def query_metric(self, *, service: str, metric_name: str, metric_semantic: str | None, window_minutes: int) -> MetricQueryResult:
        if metric_semantic not in CANONICAL_UNIT_BY_SEMANTIC:
            raise UnsupportedMetricSemanticError(
                f"metric {metric_name!r} is not supported; use one of {sorted(CANONICAL_UNIT_BY_SEMANTIC)}"
            )
        kind = "utilization" if metric_semantic == "utilization" else "http"
        series = next((s for s in self._view.series if s["service"] == service and s["kind"] == kind), None)
        if series is None:
            raise MetricProviderEmptyResultError(f"no {metric_semantic} data recorded for service {service!r}")

        window_start = self._view.observed_until - timedelta(minutes=max(1, window_minutes))
        inside = [i for i, t in enumerate(self._view.timestamps) if t > window_start]
        before = [i for i, t in enumerate(self._view.timestamps) if t <= window_start]
        value = aggregate(metric_semantic, series, inside) if inside else None
        if value is None:
            raise MetricProviderEmptyResultError(f"no {metric_semantic} data for {service!r} in the window")
        # A count over a longer history is not comparable with a count over the
        # window, so error_count has no baseline.
        baseline = None
        if before and metric_semantic != "error_count":
            baseline = aggregate(metric_semantic, series, before)

        return MetricQueryResult(
            service=service,
            metric_name=metric_name,
            metric_semantic=metric_semantic,
            unit=CANONICAL_UNIT_BY_SEMANTIC[metric_semantic],
            value=round(value, 4),
            window_minutes=window_minutes,
            baseline=None if baseline is None else round(baseline, 4),
            provider_source=PROVIDER_SOURCE,
            query_provenance={
                "from": format_time(self._view.timestamps[inside[0]]),
                "to": format_time(self._view.timestamps[inside[-1]]),
                "samples": len(inside),
                "baseline_samples": len(before),
            },
        )


class ExperimentLogProvider:
    def __init__(self, view: AgentView):
        self._view = view
        self._by_service: dict[str, list[dict]] = {}
        for record in view.log_records:
            self._by_service.setdefault(record.get("service", ""), []).append(record)

    def search_logs(
        self, *, service: str, query: str, start_time: datetime, end_time: datetime,
        request_id: str | None = None, limit: int = DEFAULT_LOG_RESULT_LIMIT,
    ) -> LogQueryResult:
        records = self._by_service.get(service, [])
        entries, total, hints = select_log_entries(
            records, service=service, query=query, start_time=start_time,
            end_time=min(end_time, self._view.observed_until), request_id=request_id, limit=limit,
        )
        if not records:
            hints = {"services_with_logs": sorted(self._by_service)}
        return LogQueryResult(
            service=service,
            query=query,
            window_minutes=max(1, round((end_time - start_time).total_seconds() / 60)),
            entries=entries,
            provider_source=PROVIDER_SOURCE,
            query_provenance={"recorded_lines_for_service": len(records)},
            total_match_count=total,
            hints=hints,
        )


def deploy_lookup(view: AgentView):
    def lookup(service: str, hours_back: int) -> dict:
        since = format_time(view.observed_until - timedelta(hours=max(1, hours_back)))
        matches = [d for d in view.deploys if d["service"] == service and d["timestamp"] >= since]
        return {"service": service, "window_hours": hours_back, "deploys": matches}

    return lookup


class ExperimentTelemetry:
    """The same recorded series and log lines the tools answer from, unaggregated.
    Like the tools, it holds nothing after `observed_until`."""

    _COLUMNS = {"error_rate": ("http", "errors"), "latency_ms": ("http", "duration_ms"), "utilization_percent": ("utilization", "value")}

    def __init__(self, view: AgentView):
        self._view = view

    def metric_buckets(self, service: str, signal: str) -> list[tuple[datetime, float, float]]:
        kind, column = self._COLUMNS[signal]
        series = next((s for s in self._view.series if s["service"] == service and s["kind"] == kind), None)
        if series is None:
            return []
        buckets = []
        for index, at in enumerate(self._view.timestamps):
            if kind == "utilization":
                value, weight = series["value"][index], 1
            else:
                value, weight = series[column][index], series["requests"][index]
            if value is not None and weight:
                buckets.append((at, float(value), float(weight)))
        return buckets

    def log_records(self) -> list[dict]:
        return list(self._view.log_records)


def run_context_for(view: AgentView) -> RunContext:
    return RunContext(
        log_provider=ExperimentLogProvider(view),
        metrics_provider=ExperimentMetricsProvider(view),
        deploys=deploy_lookup(view),
        as_of=view.observed_until,
        static_knowledge_only=True,
        telemetry=ExperimentTelemetry(view),
    )
