---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-recovery-verification-guide
document_type: recovery_verification_guide
service_scope: shared
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-08"
source_provenance: "Authored for the M9 Phase B corpus as general operational guidance for confirming incident recovery."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# Recovery Verification Guide

## Why verification matters

Remediation (a restart, a rollback, a config change) removing the
*proximate trigger* does not by itself prove the system has recovered. A
dependency can restart but still be unhealthy; a rollback can complete but
traffic may still be draining from a bad instance; metrics can look healthy
for a brief window purely by chance during low traffic.

## Verification procedure

1. **Re-query the same metric and window that triggered the alert.** If the
   incident was declared on a checkout-service error-rate threshold over a
   5-minute window, re-check that exact metric over a fresh window after
   remediation -- not a different, more favorable metric.
2. **Require a sustained healthy period, not a single sample.** A single
   healthy data point immediately after remediation can be noise. Prefer
   confirming the metric stays under threshold across at least one full
   window duration.
3. **Check the dependency that was actually implicated, not just the
   alerting service.** If checkout-service alerted because of a
   payment-service issue, confirm payment-service's own error rate/latency
   recovered, not only that checkout-service's error rate dropped (which
   could also drop simply because traffic dropped).
4. **Re-run a representative transaction if possible** (e.g. a synthetic
   checkout) rather than relying solely on aggregate metrics, which can mask
   partial failures.
5. **Only close the incident once both the metric and dependency-level
   checks pass.** Document what was checked and the values observed, so a
   later reviewer can confirm recovery was verified rather than assumed.
