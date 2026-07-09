---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-product-catalog-service-runbook
document_type: runbook
service_scope: product-catalog-service
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-08"
source_provenance: "Authored for the M9 Phase B corpus from testbed/catalog_service/main.py."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# product-catalog-service Runbook

## Ownership and responsibility

product-catalog-service exposes `GET /products` and
`GET /products/{product_id}` for product and price lookups, backed by an
internal database and cache layer.

## Who depends on product-catalog-service

- **gateway** -- routes catalog reads directly to this service.
- **cart-service** (documented elsewhere in the broader architecture) --
  calls product-catalog-service for price validation, with a local fallback
  to the last-known cached price if the catalog is unavailable. This
  fallback means a product-catalog-service outage does not necessarily
  surface as a hard failure everywhere it is used -- check whether a caller
  has a fallback path before assuming "no errors visible" means "no impact".

## Common failure modes

1. **Cache layer issues** -- stale or missing cache entries increase load on
   the underlying database and can raise latency.
2. **Database connectivity/exhaustion** -- affects both `/products` and
   `/products/{product_id}`.
3. **Deploy regression** -- check `list_recent_deploys` for this service
   when a catalog-specific error pattern appears.

## What to check first

1. product-catalog-service's own error rate and latency.
2. Whether callers with a cache fallback (e.g. cart-service) are silently
   masking impact -- absence of caller-side errors is not proof the catalog
   service is healthy.
3. Recent deploys to product-catalog-service.
