"""ARGUS M8.2 testbed: payment-service.

Terminal node of the dependency chain (gateway -> checkout-service ->
payment-service). Deliberately pure/deterministic -- no injected delay, no
fault-injection hook of any kind. Real fault injection (chaos-001 process
termination, chaos-002 latency injection) is explicitly out of scope for
M8.2 and will be driven externally (container signal / traffic shaping) by
the M8.3 chaos controller, never baked into this service's own code.
"""

import uuid

from fastapi import FastAPI
from pydantic import BaseModel

from common.observability import install_observability, setup_json_logging

SERVICE_NAME = "payment-service"

logger = setup_json_logging(SERVICE_NAME)
app = FastAPI(title="ARGUS Testbed Payment Service")
install_observability(app, SERVICE_NAME, logger)


class ChargeRequest(BaseModel):
    user_id: str
    amount_cents: int
    checkout_id: str


@app.post("/charge")
async def charge(payload: ChargeRequest):
    return {
        "transaction_id": str(uuid.uuid4()),
        "checkout_id": payload.checkout_id,
        "amount_cents": payload.amount_cents,
        "status": "charged",
    }
