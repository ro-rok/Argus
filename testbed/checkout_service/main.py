"""ARGUS M8.2 testbed: checkout-service.

Calls payment-service's POST /charge to complete a purchase. The dependency
timeout below is deliberately set to 3.0s, well under the 9000ms latency
that backend/chaos/scenarios/chaos-002.yaml (frozen M8.1 contract) will
later inject into payment-service's /charge -- so that future fault produces
a real client-side timeout (504) rather than a long hang, per M8.2's
required-behavior spec. No fault injection exists yet in this milestone;
this is purely a static configuration fact.
"""

import os
import uuid

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from common.observability import call_dependency_or_raise, install_observability, setup_json_logging

SERVICE_NAME = "checkout-service"

PAYMENT_SERVICE_URL = os.environ.get("PAYMENT_SERVICE_URL", "http://payment-service:8080")
PAYMENT_DEPENDENCY_TIMEOUT_SECONDS = float(os.environ.get("PAYMENT_DEPENDENCY_TIMEOUT_SECONDS", "3.0"))

# Flat demo price (this testbed's checkout does not itself call
# product-catalog-service for pricing -- gateway already exercises that
# dependency path when browsing).
_UNIT_PRICE_CENTS = 1999

logger = setup_json_logging(SERVICE_NAME)
app = FastAPI(title="ARGUS Testbed Checkout Service")
install_observability(app, SERVICE_NAME, logger)


class CheckoutRequest(BaseModel):
    user_id: str
    product_id: str
    quantity: int = 1


@app.post("/checkout")
async def checkout(payload: CheckoutRequest):
    checkout_id = str(uuid.uuid4())
    amount_cents = _UNIT_PRICE_CENTS * payload.quantity
    response = await call_dependency_or_raise(
        service_name=SERVICE_NAME,
        dependency="payment-service",
        method="POST",
        url=f"{PAYMENT_SERVICE_URL}/charge",
        logger=logger,
        timeout_seconds=PAYMENT_DEPENDENCY_TIMEOUT_SECONDS,
        json_body={"user_id": payload.user_id, "amount_cents": amount_cents, "checkout_id": checkout_id},
    )
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="payment-service declined charge")
    charge = response.json()
    return {
        "checkout_id": checkout_id,
        "product_id": payload.product_id,
        "quantity": payload.quantity,
        "amount_cents": amount_cents,
        "transaction_id": charge["transaction_id"],
        "status": "confirmed",
    }
