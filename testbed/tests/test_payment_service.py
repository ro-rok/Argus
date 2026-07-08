from fastapi.testclient import TestClient

from payment_service.main import app

client = TestClient(app)


def test_charge_returns_transaction_id_and_echoes_amount():
    response = client.post(
        "/charge", json={"user_id": "u1", "amount_cents": 1999, "checkout_id": "c1"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "charged"
    assert body["checkout_id"] == "c1"
    assert body["amount_cents"] == 1999
    assert body["transaction_id"]


def test_charge_rejects_missing_fields():
    response = client.post("/charge", json={"user_id": "u1"})
    assert response.status_code == 422


def test_healthz_reports_service_name():
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "payment-service"}


def test_metrics_endpoint_exposes_required_metric_names():
    client.post("/charge", json={"user_id": "u1", "amount_cents": 500, "checkout_id": "c2"})
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text
    assert "http_request_duration_seconds" in response.text
