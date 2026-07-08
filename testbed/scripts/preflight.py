#!/usr/bin/env python3
"""ARGUS M8.2 testbed preflight.

Verifies the whole testbed is actually healthy and observable end to end.
Stdlib only (urllib, subprocess, json) -- deliberately has zero dependency on
the ARGUS backend's own Python venv, since this testbed is meant to stand
alone. Run after `scripts/start.sh` (or directly -- it does not start the
stack itself):

    python3 testbed/scripts/preflight.py

Exits 0 if every check passes, 1 otherwise, printing a PASS/FAIL line per
check.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

TESTBED_DIR = Path(__file__).resolve().parents[1]
GATEWAY_URL = "http://localhost:8080"
PROMETHEUS_URL = "http://localhost:9090"

EXPECTED_CONTAINERS = [
    "gateway",
    "product-catalog-service",
    "checkout-service",
    "payment-service",
    "prometheus",
    "load-generator",
]
# load-generator has no healthcheck (it's a client, not a served endpoint) --
# only these must report Docker health status "healthy".
HEALTHCHECKED_CONTAINERS = [
    "gateway",
    "product-catalog-service",
    "checkout-service",
    "payment-service",
    "prometheus",
]
PROMETHEUS_SCRAPE_JOBS = ["gateway", "product-catalog-service", "checkout-service", "payment-service"]

_failures: list[str] = []


def _ok(label: str) -> None:
    print(f"PASS  {label}")


def _fail(label: str, detail: str) -> None:
    print(f"FAIL  {label} -- {detail}")
    _failures.append(label)


def _http_get(url: str, timeout: float = 5.0, headers: dict | None = None) -> tuple[int, bytes]:
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status, response.read()


def _http_post(url: str, body: dict, timeout: float = 5.0, headers: dict | None = None) -> tuple[int, bytes]:
    data = json.dumps(body).encode("utf-8")
    merged_headers = {"Content-Type": "application/json", **(headers or {})}
    request = urllib.request.Request(url, data=data, headers=merged_headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status, response.read()


def check_docker_and_compose_available() -> None:
    try:
        docker_version = subprocess.run(["docker", "--version"], capture_output=True, text=True, check=True)
        compose_version = subprocess.run(
            ["docker", "compose", "version"], capture_output=True, text=True, check=True
        )
        _ok(f"docker available ({docker_version.stdout.strip()})")
        _ok(f"docker compose available ({compose_version.stdout.strip()})")
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        _fail("docker/compose available", str(exc))


def _compose_ps() -> list[dict]:
    result = subprocess.run(
        ["docker", "compose", "ps", "--format", "json"],
        cwd=TESTBED_DIR,
        capture_output=True,
        text=True,
        check=True,
    )
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    return [json.loads(line) for line in lines]


def wait_for_healthy_stack(timeout_seconds: float = 120.0) -> None:
    deadline = time.time() + timeout_seconds
    last_state: dict[str, str] = {}
    while time.time() < deadline:
        try:
            containers = {c["Service"]: c for c in _compose_ps()}
        except (subprocess.CalledProcessError, json.JSONDecodeError) as exc:
            _fail("all testbed services healthy", f"could not read `docker compose ps`: {exc}")
            return

        missing = [name for name in EXPECTED_CONTAINERS if name not in containers]
        if missing:
            last_state = {name: "missing" for name in missing}
            time.sleep(2)
            continue

        last_state = {name: containers[name].get("Health", "") for name in HEALTHCHECKED_CONTAINERS}
        running_state = {name: containers[name].get("State", "") for name in EXPECTED_CONTAINERS}

        healthchecked_ok = all(last_state[name] == "healthy" for name in HEALTHCHECKED_CONTAINERS)
        load_gen_running = running_state.get("load-generator") == "running"

        if healthchecked_ok and load_gen_running:
            _ok(f"all testbed services healthy {last_state}, load-generator running")
            return
        time.sleep(2)

    _fail("all testbed services healthy", f"timed out after {timeout_seconds}s, last observed: {last_state}")


def check_gateway_serves_traffic() -> None:
    try:
        status, body = _http_get(f"{GATEWAY_URL}/healthz")
        assert status == 200, f"unexpected status {status}"
        status, body = _http_get(f"{GATEWAY_URL}/products")
        assert status == 200, f"unexpected status {status} from /products"
        products = json.loads(body)["products"]
        assert len(products) > 0, "empty product list"
        _ok(f"gateway serves traffic ({len(products)} products via /products)")
    except (urllib.error.URLError, AssertionError, json.JSONDecodeError) as exc:
        _fail("gateway serves traffic", str(exc))


def check_checkout_calls_payment() -> str | None:
    """Sends a checkout request with a caller-supplied X-Request-Id so the
    structured-log check below can grep for an exact, known value instead of
    racing log timestamps. Returns that request_id on success."""
    request_id = f"preflight-{uuid.uuid4()}"
    try:
        status, body = _http_post(
            f"{GATEWAY_URL}/checkout",
            {"user_id": "preflight-user", "product_id": "sku-001", "quantity": 1},
            headers={"X-Request-Id": request_id},
        )
        assert status == 200, f"unexpected status {status}: {body!r}"
        payload = json.loads(body)
        assert payload.get("status") == "confirmed", f"unexpected payload: {payload}"
        assert payload.get("transaction_id"), "no transaction_id in response (payment-service not reached)"
        _ok(f"checkout -> payment succeeded (transaction_id={payload['transaction_id']})")
        return request_id
    except (urllib.error.URLError, AssertionError, json.JSONDecodeError) as exc:
        _fail("checkout successfully calls payment", str(exc))
        return None


def check_prometheus_reachable() -> None:
    try:
        status, _ = _http_get(f"{PROMETHEUS_URL}/-/healthy")
        assert status == 200, f"unexpected status {status}"
        _ok("prometheus reachable")
    except (urllib.error.URLError, AssertionError) as exc:
        _fail("prometheus reachable", str(exc))


def wait_for_prometheus_scrape(timeout_seconds: float = 30.0) -> None:
    deadline = time.time() + timeout_seconds
    last_seen: dict[str, str] = {}
    while time.time() < deadline:
        try:
            status, body = _http_get(f"{PROMETHEUS_URL}/api/v1/targets")
            assert status == 200
            targets = json.loads(body)["data"]["activeTargets"]
            last_seen = {t["scrapePool"]: t["health"] for t in targets}
            if all(last_seen.get(job) == "up" for job in PROMETHEUS_SCRAPE_JOBS):
                _ok(f"prometheus scraped all expected services {last_seen}")
                return
        except (urllib.error.URLError, AssertionError, json.JSONDecodeError, KeyError):
            pass
        time.sleep(2)
    _fail("prometheus scraped all expected services", f"timed out, last observed: {last_seen}")


def check_required_metric_present_for_every_service() -> None:
    try:
        status, body = _http_get(f"{PROMETHEUS_URL}/api/v1/query?query=http_requests_total")
        assert status == 200
        result = json.loads(body)["data"]["result"]
        services_with_metric = {sample["metric"].get("service") for sample in result}
        missing = [job for job in PROMETHEUS_SCRAPE_JOBS if job not in services_with_metric]
        assert not missing, f"missing http_requests_total samples for: {missing}"
        _ok(f"http_requests_total present for all services {sorted(services_with_metric)}")
    except (urllib.error.URLError, AssertionError, json.JSONDecodeError) as exc:
        _fail("required metric present for every service", str(exc))


def check_request_id_propagated_in_logs(request_id: str | None) -> None:
    if request_id is None:
        _fail("request_id propagated across services in logs", "no request_id captured (checkout check failed)")
        return
    services_containing_id = []
    for service in ("gateway", "checkout-service", "payment-service"):
        try:
            result = subprocess.run(
                ["docker", "compose", "logs", "--no-color", service],
                cwd=TESTBED_DIR,
                capture_output=True,
                text=True,
                check=True,
            )
            if request_id in result.stdout:
                services_containing_id.append(service)
        except subprocess.CalledProcessError as exc:
            _fail("request_id propagated across services in logs", f"could not read logs for {service}: {exc}")
            return
    if len(services_containing_id) >= 2:
        _ok(f"request_id {request_id!r} propagated across {services_containing_id}")
    else:
        _fail(
            "request_id propagated across services in logs",
            f"found in only {services_containing_id} (need >= 2)",
        )


def main() -> int:
    check_docker_and_compose_available()
    wait_for_healthy_stack()
    check_gateway_serves_traffic()
    request_id = check_checkout_calls_payment()
    check_prometheus_reachable()
    wait_for_prometheus_scrape()
    check_required_metric_present_for_every_service()
    check_request_id_propagated_in_logs(request_id)

    print()
    if _failures:
        print(f"PREFLIGHT FAILED ({len(_failures)} check(s)): {_failures}")
        return 1
    print("PREFLIGHT PASSED: testbed is healthy and observable.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
