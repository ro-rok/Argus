---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-dependency-map
document_type: dependency_map
service_scope: shared
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-08"
source_provenance: "Authored for the M9 Phase B corpus from testbed service source (main.py dependency URLs/timeouts) and the existing M6 synthetic architecture chunk (data/synthetic/runbooks.json, arch-service-map)."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# Service Dependency Map

## Synchronous call graph (who calls whom on the critical path)

- `gateway` -> `product-catalog-service` (`GET /products`, `GET /products/{id}`)
- `gateway` -> `checkout-service` (`POST /checkout`)
- `checkout-service` -> `payment-service` (`POST /charge`), synchronous, with a
  configured per-call timeout (`PAYMENT_DEPENDENCY_TIMEOUT_SECONDS`, default
  3.0 seconds)
- `payment-service` -> external payment gateway (documented boundary; not a
  separate testbed process)

## What "checkout is failing" can mean

An elevated error rate or failing requests observed at checkout-service can
originate from at least three different places, and they require different
remediation:

1. **checkout-service itself regressed** (e.g. a bad deploy). Check
   `list_recent_deploys` for checkout-service first.
2. **payment-service is unavailable or erroring.** checkout-service's own
   error rate rises because its synchronous call to `/charge` fails or
   times out. Check payment-service's own error rate/latency, not just
   checkout-service's.
3. **The network path between checkout-service and payment-service is
   degraded** (connection refused/reset, DNS, or the dependency host being
   down entirely) rather than payment-service being slow. This looks
   different in logs than a slow response -- see
   `phase-b-observability-guide` for how the two are distinguished in the
   structured log/metric labels.

## Timeout and resilience configuration

- `checkout-service` -> `payment-service`: timeout budget 3.0 seconds
  (`PAYMENT_DEPENDENCY_TIMEOUT_SECONDS`). A dependency call that exceeds this
  budget is logged and counted differently from one that fails immediately
  (connection refused) -- both are dependency failures, but they point at
  different underlying problems (a slow/overloaded dependency vs. an
  unreachable one).
- No synchronous dependency in this system currently has an application-level
  circuit breaker implemented in the testbed itself; if a runbook or
  knowledge chunk describes circuit-breaker behavior for a given call, treat
  that as the *documented intended* resilience policy, and confirm from
  metrics/logs whether it was actually active for a given time window rather
  than assuming it was.

## Investigation guidance

When a cross-service slowdown or error-rate spike is reported, check each
hop in this dependency graph for the actual bottleneck rather than assuming
the service that raised the alert is the one with the root cause. Compare
error-rate and latency metrics for the alerting service *and* each of its
direct synchronous dependencies before forming a hypothesis.
