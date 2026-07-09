---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-checkout-service-runbook
document_type: runbook
service_scope: checkout-service
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-08"
source_provenance: "Authored for the M9 Phase B corpus from testbed/checkout_service/main.py."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# checkout-service Runbook

## Ownership and responsibility

checkout-service exposes `POST /checkout` and orchestrates a single
customer checkout: it validates the request and calls payment-service's
`POST /charge` synchronously before returning success or failure to the
caller (the gateway).

## Key dependency

- **payment-service** (`PAYMENT_SERVICE_URL`, default
  `http://payment-service:8080`), called synchronously with a
  `PAYMENT_DEPENDENCY_TIMEOUT_SECONDS` budget (default 3.0s). This is the
  single most common source of checkout-service-visible failures that are
  not actually checkout-service's own fault -- see `phase-b-dependency-map`.

## Common failure modes

1. **Deploy regression in checkout-service itself** -- a recent checkout-service
   deploy introduces a bug in request handling. Check `list_recent_deploys`
   for checkout-service and correlate the onset time with the deploy
   timestamp.
2. **payment-service unavailable or erroring** -- surfaces at
   checkout-service as elevated error rate on `POST /checkout`, but the root
   cause is downstream. Check payment-service's own metrics/logs rather than
   assuming checkout-service regressed.
3. **payment-service slow (not down)** -- checkout-service's own request
   latency climbs toward its timeout ceiling without any change in its own
   resource metrics; this points at dependency latency, not a checkout-service
   resource problem.

## What to check first

1. checkout-service's own error rate and latency (`query_metrics`).
2. payment-service's error rate and latency over the same window.
3. Recent deploys for both checkout-service and payment-service.
4. Logs for the specific literal failure signature relevant to whichever of
   the above looks abnormal (see `phase-b-observability-guide` for the exact
   log field values to search for).
