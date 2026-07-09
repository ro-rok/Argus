---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-real-inc-001-postmortem
document_type: postmortem
service_scope: checkout-service
knowledge_category: trusted_postmortem
trust_status: trusted
version: v1
created_at: "2026-07-08"
source_provenance: "Summarized from backend/evaluations/chaos/forensics/REAL-INC-001/report.md and findings.json (M8.7 forensic pass) and backend/chaos/artifacts/real-incidents/REAL-INC-001/run-20260708T095425Z-21c390ec/run.json. No new analysis performed; this document restates the accepted forensic conclusions in showcase/postmortem form."
knowledge_time_scope: post_incident
retrieval_eligible: false
retrieval_exclusion_reason: "Derived from and describing the diagnosis of REAL-INC-001 itself; seeding this into the retrieval corpus would let a future evaluation of this same incident retrieve its own answer. No temporal/provenance override policy applies."
derived_from_incident_id: "REAL-INC-001"
---

# Postmortem: REAL-INC-001 (chaos-001)

## What happened

A PagerDuty P1 fired for checkout-service: elevated 5xx rate and failing
customer checkout requests, alongside observed payment-dependency call
failures. The underlying chaos fault was a `SIGKILL` of the payment-service
process, producing an immediate connection failure (not a slow timeout) for
any in-flight or new call from checkout-service to payment-service.

## What ARGUS concluded

ARGUS's structured causal hypothesis named `checkout-service` as
`affected_component`, `payment-service` as `dependency_or_resource`, and
"payment dependency timeout" as `failure_mechanism`. The overall diagnosis
did not match: the actual mechanism was a connection failure, not a timeout,
and `affected_component` named the alerting service rather than the failed
one.

## Why it happened (forensic findings, M8.7)

1. **`affected_component` was ambiguous.** The field had no description
   distinguishing "the alerting/symptom service" from "the actual failed
   component". The very same investigation's free-text hypothesis and
   proposed remediation both correctly named payment-service as degraded --
   only the structured field diverged, evidence this was a schema/prompt
   ambiguity, not a reasoning failure. (Fixed in M8.8 by splitting into
   `symptom_component`/`root_cause_component`.)
2. **The two `search_logs` calls found nothing.** One used boolean `"A OR B"`
   phrasing against a provider that only matches literal substrings, so it
   was structurally guaranteed to return zero matches; the other searched
   `"5xx error"`, also zero matches. No connection-failure evidence ever
   reached the hypothesis generator, because none was ever returned by the
   tool calls actually made -- not because the tool withheld it.
3. **The word "timeout" entered via retrieved knowledge**, not evidence: the
   top-ranked retrieved runbook chunk ("Payment Dependency Timeout
   Handling") primed the investigation plan and, ultimately, the
   `failure_mechanism` field, before any real evidence was gathered.
4. **Grounding passed despite this.** The grounding contract in force at the
   time only checks that a cited evidence ID is structurally valid, not that
   its content is semantically relevant to the asserted value -- a real,
   named gap, not a bug fixed by this incident.

## Outcome

This incident directly motivated M8.8's Causal Contract V3
(`symptom_component`/`root_cause_component` split) and, once the same
boolean-query pattern reappeared in REAL-INC-002, M8.10's tool-query syntax
contract. See `phase-b-real-inc-002-postmortem` and
`phase-b-real-inc-003-postmortem` for how those changes performed.
