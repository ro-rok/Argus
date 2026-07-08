"""gateway unit tests, run without Docker.

Exercises the full architecture (gateway -> product-catalog-service,
gateway -> checkout-service -> payment-service) using real in-thread uvicorn
servers for every downstream service -- the only thing mocked is the port
each one listens on.
"""

import importlib

from fastapi.testclient import TestClient

from catalog_service.main import app as real_catalog_app
from payment_service.main import app as real_payment_app


def _reload_gateway():
    import gateway.main as gateway_main

    importlib.reload(gateway_main)
    return gateway_main


def test_gateway_lists_products_via_catalog_service(
    run_app_in_thread_factory, free_port_factory, monkeypatch
):
    catalog_port = free_port_factory()
    with run_app_in_thread_factory(real_catalog_app, catalog_port):
        monkeypatch.setenv("CATALOG_SERVICE_URL", f"http://127.0.0.1:{catalog_port}")
        monkeypatch.setenv("CHECKOUT_SERVICE_URL", "http://127.0.0.1:1")  # unused here
        gateway_main = _reload_gateway()
        client = TestClient(gateway_main.app)

        response = client.get("/products")

        assert response.status_code == 200
        assert len(response.json()["products"]) > 0


def test_gateway_get_product_404_passthrough(
    run_app_in_thread_factory, free_port_factory, monkeypatch
):
    catalog_port = free_port_factory()
    with run_app_in_thread_factory(real_catalog_app, catalog_port):
        monkeypatch.setenv("CATALOG_SERVICE_URL", f"http://127.0.0.1:{catalog_port}")
        monkeypatch.setenv("CHECKOUT_SERVICE_URL", "http://127.0.0.1:1")
        gateway_main = _reload_gateway()
        client = TestClient(gateway_main.app)

        response = client.get("/products/does-not-exist")

        assert response.status_code == 404


def test_gateway_checkout_end_to_end_through_checkout_and_payment(
    run_app_in_thread_factory, free_port_factory, monkeypatch
):
    """Full chain: gateway -> checkout-service -> payment-service, plus
    gateway -> product-catalog-service, with the same request_id
    propagated across every hop -- the exact shape M8.2's preflight script
    verifies against the real Docker stack."""
    payment_port = free_port_factory()
    catalog_port = free_port_factory()
    checkout_port = free_port_factory()

    with run_app_in_thread_factory(real_payment_app, payment_port):
        monkeypatch.setenv("PAYMENT_SERVICE_URL", f"http://127.0.0.1:{payment_port}")
        monkeypatch.setenv("PAYMENT_DEPENDENCY_TIMEOUT_SECONDS", "3.0")
        import checkout_service.main as checkout_main

        importlib.reload(checkout_main)

        with run_app_in_thread_factory(checkout_main.app, checkout_port), run_app_in_thread_factory(
            real_catalog_app, catalog_port
        ):
            monkeypatch.setenv("CATALOG_SERVICE_URL", f"http://127.0.0.1:{catalog_port}")
            monkeypatch.setenv("CHECKOUT_SERVICE_URL", f"http://127.0.0.1:{checkout_port}")
            gateway_main = _reload_gateway()
            client = TestClient(gateway_main.app)

            response = client.post(
                "/checkout",
                json={"user_id": "u1", "product_id": "sku-001", "quantity": 1},
                headers={"X-Request-Id": "gw-e2e-test-id"},
            )

            assert response.status_code == 200
            assert response.headers["X-Request-Id"] == "gw-e2e-test-id"
            body = response.json()
            assert body["status"] == "confirmed"
            assert body["transaction_id"]
