"""The deterministic first look of the gated investigation: every service and
call edge in scope, compared with its own baseline. No model is involved.

With a telemetry source (a recorded experiment) the comparisons are computed
here and recorded as evidence. Without one (live providers) the same scope is
queried through the agent's ordinary tools.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from app.domain import baseline
from app.domain.topology import TESTBED_EDGES, Edge, investigation_scope, merge_edges

PROBE_VERSION = "ARGUS_DEPENDENCY_PROBE_V1"
SERVICE_TOOL = "compare_service"
DEPENDENCY_TOOL = "compare_dependency"
COMPARISON_TOOLS = (SERVICE_TOOL, DEPENDENCY_TOOL)

SIGNALS = ("error_rate", "latency_ms", "utilization_percent")
_TIME = "%Y-%m-%dT%H:%M:%S"
_BUCKET_SECONDS = 5


def is_failed_status(status) -> bool:
    text = str(status)
    return text in ("connection_error", "timeout") or (len(text) == 3 and text.startswith("5"))


def _calls(records) -> list[dict]:
    return [r for r in records if r.get("message") == "dependency_call" and r.get("dependency") and r.get("service")]


def observed_edges(records) -> list[Edge]:
    return list(dict.fromkeys((r["service"], r["dependency"]) for r in _calls(records)))


def scope_for(service: str, telemetry) -> tuple[list[str], list[Edge]]:
    seen = observed_edges(telemetry.log_records()) if telemetry is not None else []
    return investigation_scope(service, merge_edges(TESTBED_EDGES, seen))


def compare_service(telemetry, service: str) -> dict:
    signals = {name: baseline.compare(name, telemetry.metric_buckets(service, name)) for name in SIGNALS}
    states = {s["status"] for s in signals.values()}
    status = (
        baseline.DEGRADED if baseline.DEGRADED in states
        else baseline.UNAVAILABLE if states == {baseline.UNAVAILABLE}
        else baseline.NORMAL
    )
    return {"service": service, "status": status, "signals": signals}


def _bucketed(records: list[dict], origin: datetime) -> dict[datetime, list[dict]]:
    buckets: dict[datetime, list[dict]] = {}
    for record in records:
        offset = (datetime.strptime(record["timestamp"], _TIME) - origin).total_seconds()
        start = origin + timedelta(seconds=_BUCKET_SECONDS * int(offset // _BUCKET_SECONDS))
        buckets.setdefault(start, []).append(record)
    return dict(sorted(buckets.items()))


def compare_dependency(telemetry, caller: str, callee: str) -> dict:
    """The calls one service made to another, from the caller's own log lines."""
    records = telemetry.log_records()
    calls = [r for r in _calls(records) if r["service"] == caller and r["dependency"] == callee]
    identity = {"service": caller, "dependency": callee}
    if not calls:
        return {**identity, "status": baseline.UNAVAILABLE, "reason": "no calls on this edge were recorded"}
    origin = min(datetime.strptime(r["timestamp"], _TIME) for r in records)
    buckets = _bucketed(calls, origin)
    failures = [(at, sum(is_failed_status(r.get("status_code")) for r in rows), len(rows)) for at, rows in buckets.items()]
    durations = [
        (at, sum(r.get("duration_ms") or 0 for r in rows), sum(r.get("duration_ms") is not None for r in rows))
        for at, rows in buckets.items()
    ]
    signals = {"error_rate": baseline.compare("error_rate", failures), "latency_ms": baseline.compare("latency_ms", durations)}
    states = {s["status"] for s in signals.values()}
    status = (
        baseline.DEGRADED if baseline.DEGRADED in states
        else baseline.UNAVAILABLE if states == {baseline.UNAVAILABLE}
        else baseline.NORMAL
    )
    onsets = sorted(s["onset"] for s in signals.values() if s.get("onset"))
    kinds: dict[str, int] = {}
    if status == baseline.DEGRADED:
        for record in calls:
            if record["timestamp"] >= onsets[0] and is_failed_status(record.get("status_code")):
                key = str(record["status_code"])
                kinds[key] = kinds.get(key, 0) + 1
    return {**identity, "status": status, "calls": len(calls), "failure_kinds": kinds, "signals": signals}


def run_probe(service: str, telemetry, call_tool: Callable[[str, dict], None], record: Callable[[str, dict, dict], None]) -> None:
    """`record(tool, args, result)` stores a computed comparison; `call_tool`
    runs one of the agent's tools and records it the usual way."""
    services, edges = scope_for(service, telemetry)
    if telemetry is not None:
        for name in services:
            record(SERVICE_TOOL, {"service": name}, compare_service(telemetry, name))
        for caller, callee in edges:
            record(DEPENDENCY_TOOL, {"caller": caller, "dependency": callee}, compare_dependency(telemetry, caller, callee))
        return
    for name in services:
        for metric in ("error_rate", "latency"):
            call_tool("query_metrics", {"service": name, "metric": metric, "minutes_back": 5})
    for caller, callee in edges:
        call_tool("search_logs", {"service": caller, "query": callee, "minutes_back": 5})
