"""checkout-service unit tests, run without Docker.

checkout-service's dependency call to payment-service is a real outbound
HTTP call (see common/observability.py's call_dependency), so these tests
run a real payment-service (or a throwaway slow/absent one) as an in-thread
uvicorn server rather than mocking the call -- exercising the actual
request_id propagation and timeout behavior described in M8.2's required
behavior (checkout's dependency timeout must be lower than the future
injected payment delay).

checkout_service.main reads PAYMENT_SERVICE_URL/PAYMENT_DEPENDENCY_TIMEOUT_SECONDS
from the environment at import time, so each test sets the env var(s) first
and reloads the module.
"""

import asyncio
import importlib

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from payment_service.main import app as real_payment_app


def _reload_checkout_service():
    import checkout_service.main as checkout_main

    importlib.reload(checkout_main)
    return checkout_main


def test_checkout_succeeds_against_real_payment_service(
    run_app_in_thread_factory, free_port_factory, monkeypatch
):
    port = free_port_factory()
    with run_app_in_thread_factory(real_payment_app, port):
        monkeypatch.setenv("PAYMENT_SERVICE_URL", f"http://127.0.0.1:{port}")
        monkeypatch.setenv("PAYMENT_DEPENDENCY_TIMEOUT_SECONDS", "3.0")
        checkout_main = _reload_checkout_service()
        client = TestClient(checkout_main.app)

        response = client.post(
            "/checkout", json={"user_id": "u1", "product_id": "sku-001", "quantity": 2}
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "confirmed"
        assert body["transaction_id"]
        assert body["amount_cents"] == 1999 * 2

        metrics_body = client.get("/metrics").text
        assert 'dependency_requests_total{dependency="payment-service"' in metrics_body
        assert 'dependency_duration_seconds' in metrics_body


def test_checkout_propagates_request_id_to_payment_service(
    run_app_in_thread_factory, free_port_factory, monkeypatch
):
    captured_headers: dict[str, str] = {}
    echo_app = FastAPI()

    @echo_app.post("/charge")
    async def echo_charge(request: Request):
        captured_headers["X-Request-Id"] = request.headers.get("x-request-id", "")
        return {"transaction_id": "echo-txn"}

    port = free_port_factory()
    with run_app_in_thread_factory(echo_app, port):
        monkeypatch.setenv("PAYMENT_SERVICE_URL", f"http://127.0.0.1:{port}")
        monkeypatch.setenv("PAYMENT_DEPENDENCY_TIMEOUT_SECONDS", "3.0")
        checkout_main = _reload_checkout_service()
        client = TestClient(checkout_main.app)

        response = client.post(
            "/checkout",
            json={"user_id": "u1", "product_id": "sku-001", "quantity": 1},
            headers={"X-Request-Id": "fixed-propagation-test-id"},
        )

        assert response.status_code == 200
        assert response.headers["X-Request-Id"] == "fixed-propagation-test-id"
        assert captured_headers["X-Request-Id"] == "fixed-propagation-test-id"


def test_checkout_returns_502_when_payment_service_unreachable(monkeypatch):
    monkeypatch.setenv("PAYMENT_SERVICE_URL", "http://127.0.0.1:1")  # nothing listens on port 1
    monkeypatch.setenv("PAYMENT_DEPENDENCY_TIMEOUT_SECONDS", "1.0")
    checkout_main = _reload_checkout_service()
    client = TestClient(checkout_main.app)

    response = client.post(
        "/checkout", json={"user_id": "u1", "product_id": "sku-001", "quantity": 1}
    )

    assert response.status_code == 502


def test_checkout_returns_504_when_payment_service_exceeds_timeout(
    run_app_in_thread_factory, free_port_factory, monkeypatch
):
    slow_app = FastAPI()

    @slow_app.post("/charge")
    async def slow_charge():
        await asyncio.sleep(2.0)
        return {"transaction_id": "should-not-be-reached"}

    port = free_port_factory()
    with run_app_in_thread_factory(slow_app, port):
        monkeypatch.setenv("PAYMENT_SERVICE_URL", f"http://127.0.0.1:{port}")
        monkeypatch.setenv("PAYMENT_DEPENDENCY_TIMEOUT_SECONDS", "0.5")
        checkout_main = _reload_checkout_service()
        client = TestClient(checkout_main.app)

        response = client.post(
            "/checkout", json={"user_id": "u1", "product_id": "sku-001", "quantity": 1}
        )

        assert response.status_code == 504
