---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-payment-latency-troubleshooting
document_type: runbook
service_scope: payment-service
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-09"
source_provenance: "Authored for the M9.6 Phase B corpus from testbed/payment_service's documented POST /charge contract and testbed/checkout_service/main.py's client-timeout configuration -- general operational guidance, not derived from any specific incident."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# payment-service Latency Troubleshooting

## Why "payment-service is slow" and "payment-service is down" look different upstream

payment-service's only caller in this system is checkout-service, which
holds a configured client-side timeout for its call to payment-service's
`POST /charge`. That timeout budget matters more than it might seem:

- If payment-service is **unreachable** (process down, network partition),
  checkout-service's HTTP client fails almost immediately with a connection
  error -- see `phase-b-payment-service-runbook` for that failure mode.
- If payment-service is **reachable but slow** -- responding, just later
  than usual -- checkout-service's client will wait up to its own configured
  timeout budget before giving up. The caller-visible symptom in this case
  is a timeout/504-shaped failure, not a connection error, and checkout-
  service's own observed latency will cluster near its configured timeout
  value rather than reflecting payment-service's true (possibly much
  longer) response time. This is a structurally important distinction: the
  caller's timeout budget *caps* what its own latency metric can ever show,
  even if the underlying dependency is far slower than that cap.

## What this means for triage

1. **Don't assume the caller's own latency number is the full story.** If
   checkout-service's p95 latency is elevated but appears to plateau near a
   fixed value, that plateau is a strong hint you are looking at a client
   timeout ceiling, not the dependency's true response time.
2. **Check payment-service's own latency/error metrics directly**, not just
   checkout-service's. A rising `dependency_duration_seconds`/
   `dependency_errors_total` reading on the caller's side, correlated with
   payment-service's own request-handling latency, confirms the degradation
   is really in payment-service rather than in checkout-service's own code.
3. **Distinguish "slow but eventually correct" from "hard failure".** A
   dependency that is slow -- but would have returned a valid response given
   enough time -- is a different remediation path (capacity/latency triage
   on payment-service, or reviewing whether checkout-service's timeout
   budget is appropriately sized) than a dependency that is genuinely down
   (restart/health investigation). See
   `phase-b-dependency-timeout-and-client-deadline-guide` for the general
   version of this distinction.

## Common causes of elevated payment-service latency

- Load or resource contention on payment-service itself.
- Slowness in whatever payment-service's own downstream call depends on
  (e.g. an external payment gateway).
- Network-level added latency between checkout-service and payment-service.

## What to check first

1. payment-service's own request latency (`query_metrics`), not just the
   caller's.
2. checkout-service's dependency-call error rate and whether failures look
   like timeouts rather than connection errors (see
   `phase-b-observability-guide`'s `dependency_call` status_code field).
3. Whether checkout-service's own configured timeout budget for calls to
   payment-service is documented anywhere nearby (architecture docs), so a
   plateaued latency reading can be correctly interpreted as a timeout
   ceiling rather than payment-service's true response time.
