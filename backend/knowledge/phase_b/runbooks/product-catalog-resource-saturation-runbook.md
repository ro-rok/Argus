---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-product-catalog-resource-saturation-runbook
document_type: runbook
service_scope: product-catalog-service
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-09"
source_provenance: "Authored for the M9.6 Phase B corpus from testbed/catalog_service/main.py's request-handling shape and the documented per-container CPU resource limit in testbed/docker-compose.yml -- general operational guidance, not derived from any specific incident."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# product-catalog-service Resource Saturation Runbook

## Why product-catalog-service is different from the other services

product-catalog-service has no outbound dependencies -- it serves product
data from an in-memory data structure. This means it is a **self-contained
resource-pressure candidate**: when product-catalog-service's own latency or
error rate degrades, the cause is very unlikely to be a downstream
dependency (it has none), and much more likely to be something about
product-catalog-service's own runtime environment -- most commonly,
contention for its own allocated compute resources (CPU).

This is a deliberately different failure shape from checkout-service's or
gateway's dependency-chain failures: here, the fault site and the alerting
site are typically the same service.

## What CPU resource pressure looks like from the outside

Every container in this system runs under a fixed CPU allocation. If
product-catalog-service's own process has to compete for CPU time against
other work running in the same container (or against a noisy neighbor at
the host level), its request-handling threads get scheduled less
frequently, and even very cheap, non-blocking request handling (like an
in-memory lookup) starts taking measurably longer end to end -- not because
the lookup itself got slower, but because the process spends more time
waiting for its turn on the CPU. The effect scales with how much concurrent
request volume is arriving: a lightly-loaded service under CPU contention
may show only minor jitter, while the same contention under heavier
concurrent request volume can produce a much larger, clearly visible
latency increase, because requests start queueing behind each other rather
than being serviced immediately.

Unlike a downstream-dependency failure, this failure mode typically does
**not** produce elevated error rates on its own -- requests still complete
successfully, just more slowly. A resource-pressure incident that shows
rising latency with a flat, near-zero error rate is consistent with this
pattern; a resource-pressure hypothesis paired with a large error-rate
spike deserves a second look, since CPU contention alone does not usually
cause request failures on a service with no downstream dependency.

## What to check first

1. product-catalog-service's own latency (`query_metrics`) -- rising
   latency with a flat/near-zero error rate is the expected shape.
2. Whether request volume/concurrency to product-catalog-service was
   unusually elevated around the same time -- resource contention's visible
   impact scales with concurrent load, so a volume spike occurring at the
   same time as a latency spike is a meaningful correlation.
3. Recent deploys to product-catalog-service (a code-level regression is
   still possible and should not be ruled out solely because resource
   pressure is plausible).
4. Whether the degradation self-resolves without any deploy/rollback -- pure
   resource contention (as opposed to a code defect) typically clears once
   the competing load subsides, without requiring any change to
   product-catalog-service itself.
