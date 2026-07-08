"""ARGUS M8.2 testbed: gateway service.

User-facing entrypoint. Fans out to product-catalog-service (browsing) and
checkout-service (purchase flow). Every response carries the same
X-Request-Id the caller sent (or a freshly generated one), which is
propagated unchanged to both downstream calls -- see common/observability.py.
"""

import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from common.observability import call_dependency_or_raise, install_observability, setup_json_logging

SERVICE_NAME = "gateway"

CATALOG_SERVICE_URL = os.environ.get("CATALOG_SERVICE_URL", "http://product-catalog-service:8080")
CHECKOUT_SERVICE_URL = os.environ.get("CHECKOUT_SERVICE_URL", "http://checkout-service:8080")
DEPENDENCY_TIMEOUT_SECONDS = float(os.environ.get("GATEWAY_DEPENDENCY_TIMEOUT_SECONDS", "5.0"))

logger = setup_json_logging(SERVICE_NAME)
app = FastAPI(title="ARGUS Testbed Gateway")
install_observability(app, SERVICE_NAME, logger)


class CheckoutRequest(BaseModel):
    user_id: str
    product_id: str
    quantity: int = 1


@app.get("/products")
async def list_products():
    response = await call_dependency_or_raise(
        service_name=SERVICE_NAME,
        dependency="product-catalog-service",
        method="GET",
        url=f"{CATALOG_SERVICE_URL}/products",
        logger=logger,
        timeout_seconds=DEPENDENCY_TIMEOUT_SECONDS,
    )
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="product-catalog-service unavailable")
    return response.json()


@app.get("/products/{product_id}")
async def get_product(product_id: str):
    response = await call_dependency_or_raise(
        service_name=SERVICE_NAME,
        dependency="product-catalog-service",
        method="GET",
        url=f"{CATALOG_SERVICE_URL}/products/{product_id}",
        logger=logger,
        timeout_seconds=DEPENDENCY_TIMEOUT_SECONDS,
    )
    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="product not found")
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="product-catalog-service unavailable")
    return response.json()


@app.post("/checkout")
async def checkout(payload: CheckoutRequest):
    response = await call_dependency_or_raise(
        service_name=SERVICE_NAME,
        dependency="checkout-service",
        method="POST",
        url=f"{CHECKOUT_SERVICE_URL}/checkout",
        logger=logger,
        timeout_seconds=DEPENDENCY_TIMEOUT_SECONDS,
        json_body=payload.model_dump(),
    )
    if response.status_code >= 400:
        raise HTTPException(status_code=response.status_code, detail=response.text)
    return response.json()
