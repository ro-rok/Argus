---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-rollback-procedure-guide
document_type: rollback_procedure_guide
service_scope: shared
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-08"
source_provenance: "Authored for the M9 Phase B corpus as general operational guidance for deploy-regression remediation."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# Rollback Procedure Guide

## When rollback is the right remediation

Rollback is appropriate when evidence points at a specific recent deploy of
the implicated service as the proximate cause -- e.g. the onset of the
error-rate/latency change closely follows a deploy timestamp from
`list_recent_deploys`, and no unrelated dependency shows a corresponding
change in the same window. Rollback is not the right remediation for a
downstream dependency failure that the alerting service's own deploy
history does not explain.

## Procedure

1. **Identify the last-known-good version** from `list_recent_deploys` for
   the implicated service -- the version immediately prior to the one whose
   timestamp correlates with incident onset.
2. **Roll back to that version.**
3. **Verify recovery** using `phase-b-recovery-verification-guide` -- do not
   consider the rollback complete until the same metric/window that
   triggered the alert has returned to a healthy, sustained level.
4. **Communicate** the rollback (what was rolled back, from/to which
   version, and why) so the regression can be fixed forward separately
   without re-introducing the same defect on the next deploy.

## Common mistake

Rolling back a service whose own deploy history is unrelated to the actual
failure, because it happens to be the service that raised the alert. Confirm
the deploy-correlation evidence for the *specific* service being rolled
back, not just that "a recent deploy happened somewhere in the dependency
chain."
