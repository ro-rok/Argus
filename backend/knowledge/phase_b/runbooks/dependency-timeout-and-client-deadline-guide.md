---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-dependency-timeout-and-client-deadline-guide
document_type: observability_guide
service_scope: shared
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-09"
source_provenance: "Authored for the M9.6 Phase B corpus as general architecture/operational guidance on client-side timeout semantics common to every synchronous HTTP dependency call in this system (see testbed/common/observability.py's call_dependency helper) -- not derived from any specific incident."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# Dependency Timeouts and Client Deadlines

## The general pattern

Every synchronous HTTP call one service makes to another in this system
carries a configured client-side timeout. That timeout is a *deadline the
caller imposes on itself*, not a property of the dependency being called.
Two structurally different failure classes can produce a similar-looking
"my dependency call failed" symptom, and telling them apart matters for
diagnosis:

1. **The dependency is unreachable.** The connection attempt itself fails
   (refused, reset, DNS failure) almost immediately -- the caller's timeout
   budget is never actually exhausted, because the failure happens well
   before it. Logged as a connection-error-shaped status, not a timeout.
2. **The dependency is reachable but slower than the caller's deadline.**
   The caller's client waits until its own configured timeout elapses, then
   gives up -- even though the dependency might have eventually returned a
   perfectly valid response given more time. Logged as a timeout-shaped
   status, and the caller's own observed latency for that call will be very
   close to its configured timeout value, because that value is what
   determines how long the caller waited before giving up.

## Why this matters for interpreting latency metrics

A caller's own request-duration metric, during a period where a downstream
dependency is degraded, is upper-bounded by the caller's configured timeout
for that dependency. This has a specific consequence: if you observe a
caller's latency rising and then appearing to plateau at a fixed value, that
plateau is often the caller's own timeout ceiling, not the true magnitude of
the dependency's slowdown. The dependency could be responding in twice, or
ten times, that duration -- the caller's own metrics simply cannot show that,
because the caller stopped waiting.

The correct way to measure the dependency's *actual* degradation is to look
at the dependency's own latency/error metrics directly (if available),
rather than inferring it solely from the caller's bounded observation.

## Practical triage checklist

1. Identify whether the failure mode is connection-level (near-instant,
   caller's timeout was never actually reached) or timeout-level (caller's
   observed duration clusters near its configured deadline).
2. If timeout-level: check the downstream dependency's own metrics for the
   true magnitude of its slowdown, not just the caller's capped view of it.
3. Consider whether the caller's configured timeout is appropriate for the
   dependency's normal operating envelope -- a timeout set too close to
   normal latency will trigger on minor, otherwise-tolerable slowdowns; one
   set too generously will let a badly degraded dependency hold caller
   resources for a long time before failing.
4. A downstream dependency that is "slow but would eventually succeed" calls
   for a different remediation than one that is genuinely down: capacity or
   performance triage on the dependency itself, or a review of the caller's
   own timeout budget, rather than a restart/availability investigation.
