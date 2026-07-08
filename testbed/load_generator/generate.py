"""ARGUS M8.2 testbed: lightweight load generator.

Continuously drives a small, low-rate mix of traffic through the gateway
(browse -> browse one product -> checkout) so Prometheus has non-empty
metrics and the services' structured logs have real request_id traffic to
inspect. Not a load-testing tool -- default ~1 request group/second, plain
stdlib + requests, no configurable ramp/concurrency.
"""

import json
import os
import random
import sys
import time

import requests

GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://gateway:8080")
REQUEST_INTERVAL_SECONDS = float(os.environ.get("LOAD_INTERVAL_SECONDS", "1.0"))
REQUEST_TIMEOUT_SECONDS = 5.0
PRODUCT_IDS = ["sku-001", "sku-002", "sku-003", "sku-004", "sku-005"]


def _log(level: str, event: str, **fields) -> None:
    payload = {"level": level, "service": "load-generator", "event": event, **fields}
    print(json.dumps(payload), flush=True)


def run_once() -> None:
    product_id = random.choice(PRODUCT_IDS)
    try:
        requests.get(f"{GATEWAY_URL}/products", timeout=REQUEST_TIMEOUT_SECONDS)
        requests.get(f"{GATEWAY_URL}/products/{product_id}", timeout=REQUEST_TIMEOUT_SECONDS)
        requests.post(
            f"{GATEWAY_URL}/checkout",
            json={"user_id": "load-gen-user", "product_id": product_id, "quantity": 1},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        _log("WARNING", "load_gen_request_failed", error=str(exc))


def main() -> None:
    _log("INFO", "load_generator_started", gateway_url=GATEWAY_URL, interval_seconds=REQUEST_INTERVAL_SECONDS)
    while True:
        run_once()
        time.sleep(REQUEST_INTERVAL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
