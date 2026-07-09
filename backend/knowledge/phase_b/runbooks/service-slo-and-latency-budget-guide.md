---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-service-slo-and-latency-budget-guide
document_type: observability_guide
service_scope: shared
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-09"
source_provenance: "Authored for the M9.6 Phase B corpus as general operational guidance on reading latency alerts relative to a service's own baseline -- not derived from any specific incident, and does not name any service's specific alert threshold."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# Service SLOs and Latency Budgets: Reading an Alert Relative to Baseline

## There is no single "slow" number across services

Different services in this system have very different normal operating
latencies: a service doing a simple in-memory lookup with no downstream
calls normally responds in low single-digit milliseconds, while a service
that makes a synchronous call to another service normally reflects however
long that whole chain takes. A latency reading that would be alarming for
one service (say, tens of milliseconds above its usual baseline) might be
completely unremarkable for another service whose normal baseline is
already an order of magnitude higher.

This means an alert's *absolute* latency number is much less informative on
its own than the *relative* change from that specific service's own
baseline. When triaging a latency alert:

1. Establish what this service's own normal baseline actually is (recent
   healthy-period history), rather than assuming a fixed magic number
   applies everywhere.
2. Evaluate the alerting reading as a multiple of that baseline, not just
   its raw value. A service whose latency has risen to several times its
   own normal baseline is meaningfully degraded, even if the absolute
   number still looks small compared to some other service's normal
   operating range.
3. Distinguish a modest, proportionate increase (consistent with mild
   contention or a temporary load bump) from a large, disproportionate jump
   (more consistent with a hard dependency failure, a client timeout
   ceiling being hit, or significant resource contention).

## Why this matters for root-causing, not just alerting

The *magnitude* of a latency increase, relative to baseline, is itself a
diagnostic clue about which failure class is in play:

- A jump that plateaus at a fixed ceiling regardless of how degraded the
  situation gets is often a sign of a client-side timeout budget being
  consistently hit (see
  `phase-b-dependency-timeout-and-client-deadline-guide`).
- A jump that scales with concurrent request volume, without a
  corresponding error-rate increase, is more consistent with resource
  contention on the service itself (see
  `phase-b-product-catalog-resource-saturation-runbook`).
- A jump accompanied by a large, correlated error-rate increase is more
  consistent with a downstream dependency becoming unreachable rather than
  merely slow (see `phase-b-payment-service-runbook`).

Reading the shape and relative magnitude of a latency change -- not just
whether it crossed some fixed number -- is often what actually distinguishes
these root causes from one another.
