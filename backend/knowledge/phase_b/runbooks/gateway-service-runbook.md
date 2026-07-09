---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-gateway-service-runbook
document_type: runbook
service_scope: gateway
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-08"
source_provenance: "Authored for the M9 Phase B corpus from testbed/gateway/main.py."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# gateway Runbook

## Ownership and responsibility

gateway is the public entry point: `GET /products`, `GET /products/{product_id}`,
and `POST /checkout`. It routes catalog reads to product-catalog-service
(`CATALOG_SERVICE_URL`) and checkout requests to checkout-service
(`CHECKOUT_SERVICE_URL`). It implements no business logic of its own.

## Investigation implication

Because gateway has no independent logic, an error observed at the gateway
almost always reflects a failure in whichever downstream service it routed
the request to. Gateway-level metrics/logs are useful for confirming
customer-facing impact and timing, but the root cause investigation should
move immediately to the routed-to service (checkout-service or
product-catalog-service) and that service's own dependencies -- see
`phase-b-dependency-map`.

## Common failure modes

1. **Downstream service failure propagation** -- checkout-service or
   product-catalog-service errors/timeouts surface as gateway-level errors
   on the corresponding route.
2. **Gateway itself down or misconfigured routing** -- rare; check gateway's
   own health/deploy history only after ruling out downstream causes, since
   gateway-level symptoms are far more often caused by a downstream
   dependency than by gateway's own code.
