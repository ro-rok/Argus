"""ARGUS M8.2 testbed: product-catalog-service.

Service name is deliberately `product-catalog-service` (not `catalog-service`)
to match the closed ServiceSlug vocabulary already frozen in
backend/chaos/schemas.py (ARGUS_CHAOS_SCENARIO_V1) -- chaos-003 targets this
exact service name, so the future M8.3 chaos controller can drive a fault
against this container without any name translation layer.

No outbound dependencies -- a static in-memory product list is enough to
exercise gateway -> product-catalog-service traffic and metrics.
"""

from fastapi import FastAPI, HTTPException

from common.observability import install_observability, setup_json_logging

SERVICE_NAME = "product-catalog-service"

logger = setup_json_logging(SERVICE_NAME)
app = FastAPI(title="ARGUS Testbed Product Catalog Service")
install_observability(app, SERVICE_NAME, logger)

_PRODUCTS = {
    "sku-001": {"product_id": "sku-001", "name": "Trail Running Shoes", "price_cents": 8999},
    "sku-002": {"product_id": "sku-002", "name": "Insulated Water Bottle", "price_cents": 2499},
    "sku-003": {"product_id": "sku-003", "name": "Merino Wool Socks", "price_cents": 1899},
    "sku-004": {"product_id": "sku-004", "name": "Ultralight Rain Jacket", "price_cents": 15999},
    "sku-005": {"product_id": "sku-005", "name": "Collapsible Trekking Poles", "price_cents": 5499},
}


@app.get("/products")
async def list_products():
    return {"products": list(_PRODUCTS.values())}


@app.get("/products/{product_id}")
async def get_product(product_id: str):
    product = _PRODUCTS.get(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="product not found")
    return product
