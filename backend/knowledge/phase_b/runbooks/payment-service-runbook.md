---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-payment-service-runbook
document_type: runbook
service_scope: payment-service
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-08"
source_provenance: "Authored for the M9 Phase B corpus from testbed/payment_service/main.py and the documented external-gateway dependency boundary."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# payment-service Runbook

## Ownership and responsibility

payment-service exposes `POST /charge`, called synchronously by
checkout-service on every checkout. In the full system architecture,
payment-service is documented as calling an external payment gateway
("PayFlow") to actually process the charge; payment-service itself is the
boundary between ARGUS's own services and that external dependency.

## Who depends on payment-service

- **checkout-service** -- the only synchronous caller in this system. A
  payment-service outage or degradation is typically first *observed* as an
  error-rate or latency alert on checkout-service, not on payment-service
  directly, unless payment-service's own dashboards/alerts are checked
  explicitly.

## Common failure modes

1. **Process unavailable** -- payment-service is not running or not
   reachable on the network. From a caller's perspective this looks like a
   connection failure (connection refused/reset), not a slow response --
   see `phase-b-observability-guide` for how `dependency_call` logs
   distinguish `connection_error` from `timeout`.
2. **Elevated latency** -- payment-service is running but slow, e.g. under
   load or waiting on its own upstream (the external gateway). Callers see
   this as rising latency approaching their timeout budget, not outright
   connection failures.
3. **External gateway degradation** -- if payment-service's own dependency
   (the external gateway) is degraded, payment-service's own latency/error
   metrics will reflect that even though payment-service's own code and
   infrastructure are healthy.

## What to check first

1. payment-service's own error rate and latency (`query_metrics`), not just
   the alerting caller's.
2. Whether payment-service's process is reachable at all (a
   `connection_error` status_code label on the caller's `dependency_call`
   logs is a strong signal of this vs. a `timeout` label).
3. Recent deploys to payment-service.
