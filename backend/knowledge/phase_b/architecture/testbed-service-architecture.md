---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-testbed-service-architecture
document_type: architecture_overview
service_scope: shared
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-08"
source_provenance: "Authored for the M9 Phase B corpus from direct inspection of testbed/gateway/main.py, testbed/checkout_service/main.py, testbed/payment_service/main.py, testbed/catalog_service/main.py, and testbed/common/observability.py."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# ARGUS Testbed Service Architecture

The ARGUS chaos testbed runs four FastAPI services behind a gateway, all
instrumented with the same shared structured-logging and Prometheus
middleware (`testbed/common/observability.py`).

## Services

- **gateway** -- the public entry point. Exposes `GET /products`,
  `GET /products/{product_id}`, and `POST /checkout`. Routes catalog reads to
  product-catalog-service and checkout requests to checkout-service; it does
  not implement business logic itself.
- **checkout-service** -- exposes `POST /checkout`. On each checkout it
  synchronously calls payment-service's `POST /charge` endpoint
  (`PAYMENT_SERVICE_URL`, default `http://payment-service:8080`) with a
  configurable per-request timeout (`PAYMENT_DEPENDENCY_TIMEOUT_SECONDS`,
  default `3.0` seconds).
- **payment-service** -- exposes `POST /charge`. Represents the system's
  payment-processing boundary; in the full architecture it is documented as
  calling an external PayFlow gateway, though the testbed itself simulates
  this boundary rather than calling a real third party.
- **product-catalog-service** -- exposes `GET /products` and
  `GET /products/{product_id}` for product/price lookups.

## Shared observability surface

Every service exposes:

- `GET /healthz` -- liveness/readiness check, returns `{"status": "ok", "service": <name>}`.
- `GET /metrics` -- Prometheus exposition endpoint.

Every inbound HTTP request is assigned or propagates an `X-Request-Id`
header, attached to every structured log line emitted while handling that
request, so a single request can be traced across services. See
`phase-b-observability-guide` for the full structured-log field reference
and the Prometheus metric names.

## Why this matters for investigation

Because the gateway has no business logic of its own, a checkout-facing
alert (elevated 5xx rate, failing checkout requests) does not by itself tell
you which service actually failed -- checkout-service is often the
*symptom* location (it raises the alert because its own synchronous call to
a dependency failed or was slow), while the *root cause* may live in
payment-service, product-catalog-service, or the network path between them.
Always check the dependency chain (`phase-b-dependency-map`) before
concluding the alerting service itself regressed.
