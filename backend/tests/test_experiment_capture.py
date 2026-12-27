"""The export logic of a capture, without Docker."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from argus_lab import bundle, capture
from argus_lab.replay import ExperimentMetricsProvider
from chaos.schemas import ChaosScenario

START = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def test_counter_increments_handle_restarts_and_new_series():
    steps = [0.0, 5.0, 10.0, 15.0, 20.0]
    assert capture.increments({0.0: 100, 5.0: 110, 15.0: 3, 20.0: 9}, steps) == [None, 10, None, 3, 6]
    assert capture.increments({10.0: 4, 15.0: 4}, steps) == [None, None, 4, 0, None]


def test_metrics_export_sums_series_and_converts_seconds():
    def fetch(expression, start, end):
        def values(*numbers):
            return [[start + 5 * i, str(n)] for i, n in enumerate(numbers)]

        if expression.startswith("http_requests_total"):
            assert "/healthz|/metrics" in expression
            return [
                {"metric": {"service": "checkout-service", "status_code": "200"}, "values": values(10, 15, 20)},
                {"metric": {"service": "checkout-service", "status_code": "502"}, "values": values(0, 5, 10)},
            ]
        if expression.startswith("http_request_duration"):
            return [{"metric": {"service": "checkout-service"}, "values": values(1.0, 1.5, 2.0)}]
        return []

    metrics = capture.build_metrics(fetch, START, START + timedelta(seconds=10))
    (series,) = metrics["series"]
    assert series["requests"] == [None, 10.0, 10.0]
    assert series["errors"] == [None, 0.0, 0.0]
    assert series["duration_ms"] == [None, 500.0, 500.0]


def test_log_export_counts_what_it_leaves_out():
    def line(path, status, second=0):
        return (f'{{"timestamp":"2026-01-01T12:00:0{second}","level":"INFO","service":"gateway",'
                f'"message":"http_request","path":"{path}","status_code":{status}}}')

    raw = "\n".join(
        ["not json", line("/healthz", 200), line("/metrics", 200)]
        + [line("/products", 200)] * 8 + [line("/products", 502)] * 8
        + ['{"timestamp":"2025-12-31T00:00:00","message":"old"}']
    )
    records, excluded = capture.build_logs({"gateway": raw}, START, START + timedelta(seconds=30))
    assert [r["status_code"] for r in records].count(200) == 5
    assert [r["status_code"] for r in records].count(502) == 8
    assert (excluded["probe_request_lines_excluded"], excluded["successful_request_lines_sampled_out"]) == (2, 3)


class _BrokenTestbed:
    def __init__(self):
        self.torn_down = False

    def up(self):
        raise RuntimeError("no docker here")

    def down(self):
        self.torn_down = True

    def leftovers(self):
        return []

    def diagnostics(self, folder):
        folder.mkdir(parents=True, exist_ok=True)


def test_a_failed_capture_is_torn_down_and_marked_incomplete(tmp_path):
    testbed = _BrokenTestbed()
    path, manifest = capture.capture("chaos-001", tmp_path, testbed=testbed, diagnostics_dir=tmp_path / "diag")
    assert testbed.torn_down
    assert manifest["outcome"]["status"] == "incomplete"
    assert manifest["replayable"] is False
    assert "no docker here" in manifest["outcome"]["capture_errors"][0]
    bundle.verify_bundle(path)


def test_agent_visible_identifiers_and_alert_name_no_fault():
    from chaos.controller.runner import resolve_scenario

    scenario = resolve_scenario("chaos-001")
    experiment_id, incident_id = capture.neutral_ids("chaos-001", START)
    alert = capture.agent_alert(scenario, incident_id, START, START)
    text = f"{experiment_id} {alert}".lower()
    for word in ("chaos", "kill", "sigkill", "payment", "inject"):
        assert word not in text, word


def test_no_scenario_alert_names_its_cause():
    moment = datetime(2026, 1, 1, 12, 0, 0)
    scenarios = sorted((Path(__file__).resolve().parents[1] / "chaos" / "scenarios").glob("chaos-*.yaml"))
    assert len(scenarios) == 3
    for path in scenarios:
        scenario = ChaosScenario.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        text = capture.agent_alert(scenario, "EXP-1", moment, moment)["alert_text"].lower()
        for word in ("baseline", "pressure", "stress", "terminat", "kill", "inject", "chaos", "netem"):
            assert word not in text, f"{path.stem}: {word}"
        assert "above" in text
