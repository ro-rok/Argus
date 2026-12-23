"""Runs one real fault experiment on the Docker testbed and exports a bundle.

    python -m argus_lab capture chaos-001 experiments/

Needs Docker; no model and no API key is involved. The testbed is always torn
down, and the bundle records whether the fault was observed, whether recovery
was observed and whether cleanup left anything behind. An experiment missing
any of those is marked `incomplete`, never silently accepted.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import platform
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

from argus_lab.bundle import TIME_FORMAT, format_time, write_bundle

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPOSE_FILE = REPO_ROOT / "testbed" / "docker-compose.yml"
SERVICES = ("gateway", "product-catalog-service", "checkout-service", "payment-service")
PROMETHEUS_URL = "http://localhost:9090"
STEP_SECONDS = 5
PROBE_PATHS = ("/healthz", "/metrics")
SUCCESS_LINES_PER_SECOND = 5

#: The controller's default of 90s is shorter than the time chaos-002 takes to
#: cross its thresholds (measured at about 90-100s).
EXPECTED_SIGNAL_TIMEOUT_SECONDS = 180.0

_COUNTERS = {
    "http": (("service",), {
        "requests": "http_requests_total",
        "errors": "http_request_errors_total",
        "duration_ms": "http_request_duration_seconds_sum",
    }),
    "dependency": (("service", "dependency"), {
        "requests": "dependency_requests_total",
        "errors": "dependency_errors_total",
        "duration_ms": "dependency_duration_seconds_sum",
    }),
}


class Testbed:
    """The compose stack. Every command is a fixed argument list."""

    def _compose(self, *args: str, timeout: int = 600) -> str:
        completed = subprocess.run(
            ["docker", "compose", "-f", str(COMPOSE_FILE), *args],
            capture_output=True, text=True, timeout=timeout,
        )
        if completed.returncode != 0:
            raise RuntimeError(f"docker compose {args[0]} failed: {completed.stderr[-2000:]}")
        return completed.stdout

    def up(self) -> None:
        self._compose("up", "-d", "--build", "--wait", "--wait-timeout", "240")

    def logs(self, service: str) -> str:
        return self._compose("logs", "--no-color", "--no-log-prefix", service)

    def down(self) -> None:
        self._compose("down", "-v", "--remove-orphans", timeout=180)

    def leftovers(self) -> list[str]:
        completed = subprocess.run(
            ["docker", "ps", "-a", "--filter", "label=argus.testbed=true", "--format", "{{.Names}}"],
            capture_output=True, text=True, timeout=60,
        )
        return completed.stdout.split() if completed.returncode == 0 else ["<docker ps failed>"]

    def diagnostics(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        for name, args in (("ps.txt", ("ps", "-a")), ("logs.txt", ("logs", "--no-color", "--tail", "200"))):
            try:
                (folder / name).write_text(self._compose(*args, timeout=60), encoding="utf-8")
            except (RuntimeError, subprocess.TimeoutExpired) as error:
                (folder / name).write_text(f"unavailable: {error}\n", encoding="utf-8")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def query_range(expression: str, start: float, end: float, *, client: httpx.Client) -> list[dict]:
    response = client.get(
        f"{PROMETHEUS_URL}/api/v1/query_range",
        params={"query": expression, "start": start, "end": end, "step": STEP_SECONDS},
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") != "success":
        raise RuntimeError(f"Prometheus range query failed for {expression}")
    return payload["data"]["result"]


def increments(samples: dict[float, float], steps: list[float]) -> list[float | None]:
    """Per-step increase of one counter series.

    A value lower than the last one seen is a restart, so the whole value is new
    (as Prometheus treats resets). A series first seen after the first step was
    created by its first event, so its whole value is new too. The first step of
    the range has no predecessor and stays unknown.
    """
    result: list[float | None] = []
    previous: float | None = None
    for index, step in enumerate(steps):
        value = samples.get(step)
        if value is None:
            result.append(None)
            continue
        if previous is None:
            result.append(None if index == 0 else value)
        else:
            result.append(value - previous if value >= previous else value)
        previous = value
    return result


def _add(total: list, values: list) -> list:
    return [b if a is None else a if b is None else a + b for a, b in zip(total, values)]


def build_metrics(fetch, start: datetime, end: datetime) -> dict:
    """`fetch(expression, start_epoch, end_epoch)` returns a range-query result."""
    first = int(start.timestamp()) // STEP_SECONDS * STEP_SECONDS
    steps = [float(t) for t in range(first, int(end.timestamp()) + 1, STEP_SECONDS)]
    series: dict[tuple, dict] = {}

    for kind, (labels, columns) in _COUNTERS.items():
        for column, metric in columns.items():
            selector = '{endpoint!~"/healthz|/metrics"}' if kind == "http" else ""
            for item in fetch(metric + selector, steps[0], steps[-1]):
                key = (kind,) + tuple(item["metric"].get(label, "") for label in labels)
                entry = series.setdefault(key, {
                    "kind": kind,
                    **{label: item["metric"].get(label, "") for label in labels},
                    **{name: [None] * len(steps) for name in columns},
                })
                samples = {float(t): float(v) for t, v in item["values"]}
                scale = 1000.0 if column == "duration_ms" else 1.0
                values = [None if v is None else v * scale for v in increments(samples, steps)]
                entry[column] = _add(entry[column], values)

    # A series with requests but no error series simply had no errors.
    for entry in series.values():
        entry["errors"] = [
            0.0 if error is None and requests is not None else error
            for error, requests in zip(entry["errors"], entry["requests"])
        ]
        for column in ("requests", "errors", "duration_ms"):
            entry[column] = [None if v is None else round(v, 3) for v in entry[column]]

    for item in fetch("utilization_percent", steps[0], steps[-1]):
        samples = {float(t): float(v) for t, v in item["values"]}
        series[("utilization", item["metric"].get("service", ""))] = {
            "kind": "utilization",
            "service": item["metric"].get("service", ""),
            "value": [None if t not in samples else round(samples[t], 2) for t in steps],
        }

    return {
        "step_seconds": STEP_SECONDS,
        "timestamps": [format_time(datetime.fromtimestamp(t, timezone.utc)) for t in steps],
        "series": [series[key] for key in sorted(series)],
        "source": "Prometheus range queries over the testbed's counters; values are increases per step.",
    }


def build_logs(raw_by_service: dict[str, str], start: datetime, end: datetime) -> tuple[list[dict], dict]:
    """Structured records in the window. Health and scrape requests are left out,
    and successful request lines are capped per second; both are counted."""
    low, high = start.strftime(TIME_FORMAT), end.strftime(TIME_FORMAT)
    records, probes, sampled_out, seen = [], 0, 0, {}
    for service in sorted(raw_by_service):
        for line in raw_by_service[service].splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            timestamp = record.get("timestamp")
            if not isinstance(timestamp, str) or not low <= timestamp <= high:
                continue
            if record.get("message") == "http_request":
                if record.get("path") in PROBE_PATHS:
                    probes += 1
                    continue
                status = record.get("status_code")
                if isinstance(status, int) and status < 400:
                    key = (service, record.get("path"), timestamp)
                    seen[key] = seen.get(key, 0) + 1
                    if seen[key] > SUCCESS_LINES_PER_SECOND:
                        sampled_out += 1
                        continue
            records.append(record)
    records.sort(key=lambda r: (r["timestamp"], r.get("service", "")))
    return records, {
        "probe_request_lines_excluded": probes,
        "successful_request_lines_sampled_out": sampled_out,
        "successful_request_lines_kept_per_second": SUCCESS_LINES_PER_SECOND,
    }


def _environment() -> dict:
    def run(*args):
        try:
            return subprocess.run(args, capture_output=True, text=True, timeout=30).stdout.strip() or None
        except (OSError, subprocess.TimeoutExpired):
            return None

    return {
        "kind": "github_actions" if os.getenv("GITHUB_ACTIONS") else "local",
        "workflow_run_id": os.getenv("GITHUB_RUN_ID"),
        "kernel": platform.release(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "docker": run("docker", "version", "--format", "{{.Server.Version}}"),
        "compose": run("docker", "compose", "version", "--short"),
    }


def _git_commit() -> str | None:
    completed = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True)
    return completed.stdout.strip() or None


def _bundle_time(value: str | None) -> str | None:
    """The controller's offset timestamps in the bundle's naive-UTC form."""
    return format_time(datetime.fromisoformat(value).astimezone(timezone.utc)) if value else None


def neutral_ids(scenario_id: str, started: datetime) -> tuple[str, str]:
    """Identifiers the agent may see: nothing in them names the fault."""
    digest = hashlib.sha256(f"{scenario_id}:{started.isoformat()}".encode()).hexdigest()[:8]
    return f"exp-{started:%Y%m%d}-{digest}", f"EXP-{digest.upper()}"


#: Scenario alert texts explain how their thresholds were calibrated, and one of
#: those notes names the injected cause. A real page carries no such note.
_CALIBRATION_NOTE = re.compile(r"\s*\([^()]*baseline[^()]*\)")


def agent_alert(scenario, incident_id: str, fired_at: datetime, observed_until: datetime) -> dict:
    signals = scenario.expected_observable_signals
    text = "; ".join(signal.human_alert_description for signal in signals).replace(", env: chaos-testbed", "")
    text = _CALIBRATION_NOTE.sub("", text)
    return {
        "incident_id": incident_id,
        "service": scenario.observed_alert_service,
        "alert_text": text,
        "symptoms": [f"{s.observed_on_service} {s.metric_semantic.replace('_', ' ')} above threshold" for s in signals],
        "fired_at": format_time(fired_at),
        "observed_until": format_time(observed_until),
    }


def ground_truth(scenario) -> dict:
    dimensions = scenario.ground_truth_causal_dimensions.model_dump()
    return {
        "scenario_id": scenario.scenario_id,
        "fault_type": scenario.fault_type,
        "injection_spec": scenario.injection_spec.model_dump(),
        "expected_root_cause_component": scenario.target_service,
        "expected_symptom_component": scenario.observed_alert_service,
        "mechanism_summary": dimensions["failure_mechanism"],
        "causal_dimensions": dimensions,
    }


def events_from(record) -> list[dict]:
    events = [
        {"at": _bundle_time(phase.started_at), "type": "phase", "phase": phase.phase.value,
         "status": phase.status.value, "ended_at": _bundle_time(phase.ended_at), "detail": phase.detail}
        for phase in record.phases if phase.started_at
    ]
    for name, at in (("fault_injected", record.fault_injected_at), ("alert_ready", record.alert_ready_at),
                     ("fault_removed", record.fault_removed_at)):
        if at:
            events.append({"at": _bundle_time(at), "type": name})
    for phase, summary in (("baseline", record.baseline_signal_summary), ("fault", record.fault_signal_summary),
                           ("recovery", record.recovery_signal_summary)):
        for observation in summary.observations if summary else []:
            events.append({"at": _bundle_time(observation.observed_at), "type": f"{phase}_observation", **observation.model_dump(
                include={"service", "metric_semantic", "observed_value", "observed_unit", "satisfied"})})
    return sorted(events, key=lambda event: event["at"])


def capture(
    scenario_id: str,
    out_root: Path,
    *,
    baseline_seconds: int = 90,
    hold_seconds: int = 60,
    diagnostics_dir: Path | None = None,
    testbed: Testbed | None = None,
) -> tuple[Path, dict]:
    from chaos.controller.docker_client import RealDockerClient
    from chaos.controller.providers import build_log_provider, build_metrics_provider
    from chaos.controller.runner import ChaosController, resolve_scenario

    scenario = resolve_scenario(scenario_id)
    testbed = testbed or Testbed()
    started = _utcnow()
    experiment_id, incident_id = neutral_ids(scenario_id, started)
    observed: dict[str, datetime] = {}
    record = metrics = None
    logs, exclusions, errors = [], {}, []

    def hold(_scenario, _record):
        observed["fired_at"] = _utcnow()
        time.sleep(hold_seconds)
        observed["until"] = _utcnow()

    try:
        testbed.up()
        window_start = _utcnow()
        time.sleep(baseline_seconds)
        controller = ChaosController(
            docker=RealDockerClient(),
            metrics_provider=build_metrics_provider(provider_name="prometheus", prometheus_url=PROMETHEUS_URL),
            log_provider=build_log_provider(provider_name="structured", log_source=str(REPO_ROOT / "testbed")),
        )
        record = controller.run(
            scenario, dry_run=False, persist=False, on_alert_ready=hold,
            expected_signal_timeout_seconds=EXPECTED_SIGNAL_TIMEOUT_SECONDS,
        )
        time.sleep(2 * STEP_SECONDS)  # let the last samples be scraped
        window_end = _utcnow()
        with httpx.Client(timeout=30) as client:
            metrics = build_metrics(
                lambda expression, a, b: query_range(expression, a, b, client=client), window_start, window_end
            )
        logs, exclusions = build_logs({s: testbed.logs(s) for s in SERVICES}, window_start, window_end)
    except Exception as error:  # noqa: BLE001 -- recorded, then cleanup still runs
        errors.append(f"{type(error).__name__}: {error}"[:500])
    finally:
        if diagnostics_dir is not None:
            testbed.diagnostics(diagnostics_dir / scenario_id)
        try:
            testbed.down()
        except Exception as error:  # noqa: BLE001
            errors.append(f"teardown: {type(error).__name__}: {error}"[:500])
        leftovers = testbed.leftovers()

    outcome = {
        "signal_observed": bool(record and record.fault_signal_summary and record.fault_signal_summary.satisfied),
        "fault_injected": bool(record and record.fault_injected_at),
        "fault_removed": bool(record and record.fault_removed_at),
        "recovery_observed": bool(record and record.recovery_signal_summary and record.recovery_signal_summary.satisfied),
        "recovery_wait_seconds": round(record.recovery_signal_summary.waited_seconds, 1)
        if record and record.recovery_signal_summary else None,
        "resources_cleaned": not leftovers,
        "leftover_containers": leftovers,
        "chaos_run_errors": list(record.safe_error_classifications) if record else [],
        "capture_errors": errors,
    }
    complete = all(outcome[k] for k in ("signal_observed", "fault_removed", "recovery_observed", "resources_cleaned"))
    outcome["status"] = "complete" if complete and logs and metrics and not errors else "incomplete"

    finished = _utcnow()
    until = observed.get("until", finished)
    metrics = metrics or {"step_seconds": STEP_SECONDS, "timestamps": [], "series": []}
    target = Path(out_root) / experiment_id
    manifest = write_bundle(
        target,
        manifest={
            "experiment_id": experiment_id,
            "origin": "recorded_real",
            "title": scenario.title,
            "replayable": bool(logs and metrics["series"] and outcome["signal_observed"]),
            "scenario": {"id": scenario.scenario_id, "contract_version": scenario.contract_version},
            "git_commit": _git_commit(),
            "environment": _environment(),
            "captured_at": format_time(started),
            "duration_seconds": round((finished - started).total_seconds(), 1),
            "faults": [{
                "type": scenario.fault_type,
                "injected_at": _bundle_time(record.fault_injected_at) if record else None,
                "removed_at": _bundle_time(record.fault_removed_at) if record else None,
            }],
            "outcome": outcome,
            "models": [],
            "telemetry": {
                "logs": {"available": bool(logs), "lines": len(logs), **exclusions},
                "metrics": {"available": bool(metrics["series"]), "series": len(metrics["series"]),
                            "step_seconds": STEP_SECONDS},
                "traces": {"available": False, "reason": "The testbed emits no distributed traces."},
            },
            "reproducibility": {
                "baseline_seconds": baseline_seconds,
                "hold_seconds": hold_seconds,
                "command": f"python -m argus_lab capture {scenario_id} <dir>",
                "note": "A rerun injects the same fault; timings and values will differ.",
            },
        },
        alert=agent_alert(scenario, incident_id, observed.get("fired_at", until), until),
        logs=logs,
        metrics=metrics,
        deploys=[],
        events=events_from(record) if record else [],
        ground_truth=ground_truth(scenario),
    )
    return target, manifest
