"""M8.3 live provider smoke test.

Proves the real PrometheusMetricsProvider and StructuredLogProvider work
against an already-running M8.2 testbed (`testbed/scripts/start.sh`) --
NOT a full ARGUS investigation, no graph/agent code is touched here at all.
Constructs both real providers directly (bypassing Settings/env selection
entirely, so this script's behavior does not depend on whatever
METRICS_PROVIDER/LOG_PROVIDER happen to be set in the shell) and asserts:

  1. a real metric is queried (latency, against the gateway's own
     http_request_duration_seconds histogram)
  2. a real structured log is found (via `docker compose logs gateway`)
  3. both results' provider_source identifies the real backend
  4. no "mock" marker appears anywhere in either result

Run with the testbed already up:
    testbed/scripts/start.sh
    .venv/bin/python backend/scripts/m8_3_provider_smoke_test.py
"""

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.providers.observability.logs.structured import StructuredLogProvider  # noqa: E402
from app.providers.observability.metrics.prometheus import PrometheusMetricsProvider  # noqa: E402

PROMETHEUS_URL = "http://localhost:9090"
TESTBED_LOG_SOURCE = str(REPO_ROOT / "testbed")

_failures: list[str] = []


def _ok(label: str, detail: str = "") -> None:
    print(f"PASS  {label}" + (f" -- {detail}" if detail else ""))


def _fail(label: str, detail: str) -> None:
    print(f"FAIL  {label} -- {detail}")
    _failures.append(label)


def main() -> int:
    print(f"Prometheus: {PROMETHEUS_URL}")
    print(f"Testbed log source: {TESTBED_LOG_SOURCE}")
    print()

    # 1. Real metric query -----------------------------------------------
    metrics_provider = PrometheusMetricsProvider(base_url=PROMETHEUS_URL)
    try:
        metric_result = metrics_provider.query_metric(
            service="gateway", metric_name="p95_latency", metric_semantic="latency", window_minutes=10
        )
        _ok("real metric queried", f"gateway latency = {metric_result.value:.2f} {metric_result.unit}")
    except Exception as error:
        _fail("real metric queried", f"{type(error).__name__}: {error}")
        metric_result = None

    # 2. Real structured log search ---------------------------------------
    log_provider = StructuredLogProvider(log_source=TESTBED_LOG_SOURCE)
    from datetime import datetime, timedelta, timezone

    end_time = datetime.now(timezone.utc).replace(tzinfo=None)
    start_time = end_time - timedelta(minutes=30)
    try:
        log_result = log_provider.search_logs(service="gateway", query="", start_time=start_time, end_time=end_time, limit=5)
        if log_result.match_count > 0:
            _ok("real structured log found", f"{log_result.match_count} entries, e.g. {log_result.entries[0].message[:100]!r}")
        else:
            _fail("real structured log found", "zero entries returned (is the load-generator running?)")
        log_result_for_check = log_result
    except Exception as error:
        _fail("real structured log found", f"{type(error).__name__}: {error}")
        log_result_for_check = None

    # 3 + 4. provider_source identifies the real backend, no mock marker ---
    if metric_result is not None:
        if metric_result.provider_source == "prometheus":
            _ok("metric provider_source identifies real backend", metric_result.provider_source)
        else:
            _fail("metric provider_source identifies real backend", metric_result.provider_source)

        serialized_metric = json.dumps(
            {
                "service": metric_result.service,
                "metric_semantic": metric_result.metric_semantic,
                "provider_source": metric_result.provider_source,
                "query_provenance": metric_result.query_provenance,
            }
        )
        if "mock" not in serialized_metric.lower():
            _ok("no mock marker in metric result")
        else:
            _fail("no mock marker in metric result", serialized_metric)

    if log_result_for_check is not None:
        if log_result_for_check.provider_source == "structured":
            _ok("log provider_source identifies real backend", log_result_for_check.provider_source)
        else:
            _fail("log provider_source identifies real backend", log_result_for_check.provider_source)

        serialized_log = json.dumps(
            {
                "service": log_result_for_check.service,
                "provider_source": log_result_for_check.provider_source,
                "query_provenance": log_result_for_check.query_provenance,
                "entries": [entry.message for entry in log_result_for_check.entries],
            }
        )
        if "mock" not in serialized_log.lower():
            _ok("no mock marker in log result")
        else:
            _fail("no mock marker in log result", serialized_log)

    print()
    if _failures:
        print(f"SMOKE TEST FAILED ({len(_failures)} check(s)): {_failures}")
        return 1
    print("SMOKE TEST PASSED: real Prometheus metrics + real structured logs are live.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
