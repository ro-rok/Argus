from fastapi.testclient import TestClient

from catalog_service.main import app

client = TestClient(app)


def test_list_products_returns_nonempty_list():
    response = client.get("/products")
    assert response.status_code == 200
    products = response.json()["products"]
    assert len(products) > 0
    assert {"product_id", "name", "price_cents"} <= products[0].keys()


def test_get_known_product_returns_200():
    response = client.get("/products/sku-001")
    assert response.status_code == 200
    assert response.json()["product_id"] == "sku-001"


def test_get_unknown_product_returns_404():
    response = client.get("/products/does-not-exist")
    assert response.status_code == 404


def test_healthz_reports_service_name():
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "product-catalog-service"}


def test_metrics_endpoint_exposes_required_metric_names():
    client.get("/products")  # generate at least one sample
    response = client.get("/metrics")
    assert response.status_code == 200
    body = response.text
    for metric_name in ("http_requests_total", "http_request_duration_seconds"):
        assert metric_name in body


def test_request_id_is_generated_and_echoed_when_absent():
    response = client.get("/products")
    assert "X-Request-Id" in response.headers
    assert response.headers["X-Request-Id"] != "-"


def test_request_id_is_propagated_when_supplied():
    response = client.get("/products", headers={"X-Request-Id": "test-fixed-id-123"})
    assert response.headers["X-Request-Id"] == "test-fixed-id-123"
