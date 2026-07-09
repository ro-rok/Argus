---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-real-inc-002-postmortem
document_type: postmortem
service_scope: checkout-service
knowledge_category: trusted_postmortem
trust_status: trusted
version: v1
created_at: "2026-07-08"
source_provenance: "Summarized from backend/evaluations/chaos/forensics/REAL-INC-002/report.md and findings.json (M8.9 forensic pass) and backend/chaos/artifacts/real-incidents/REAL-INC-002/run-20260708T170507Z-4826ef46/run.json. No new analysis performed; this document restates the accepted forensic conclusions in showcase/postmortem form."
knowledge_time_scope: post_incident
retrieval_eligible: false
retrieval_exclusion_reason: "Derived from and describing the diagnosis of REAL-INC-002 itself; seeding this into the retrieval corpus would let a future evaluation of this same incident retrieve its own answer. No temporal/provenance override policy applies."
derived_from_incident_id: "REAL-INC-002"
---

# Postmortem: REAL-INC-002 (chaos-001)

## What happened

The same chaos-001 fault class as REAL-INC-001 (a `SIGKILL` of
payment-service, producing an immediate connection failure) was run again
after M8.8 introduced Causal Contract V3, which splits the ambiguous
`affected_component` field into explicit `symptom_component` and
`root_cause_component` fields.

## What ARGUS concluded

`symptom_component_correct` and `root_cause_component_correct` were both
`True` -- the V3 schema split resolved REAL-INC-001's ambiguity finding
directly: the agent correctly named checkout-service as the symptom and
payment-service as the root cause. `failure_mechanism_correct` was `False`:
the agent again described a timeout/degradation-style mechanism rather than
the actual immediate connection failure.

## Why the mechanism was still wrong (forensic findings, M8.9)

One of the `search_logs` calls used boolean-style phrasing --
`"payment dependency failures OR circuit breaker activations OR connection
pool exhausted"` -- against `StructuredLogProvider.search_logs()`, which has
always done plain literal substring matching and does not parse `OR`. This
query was structurally guaranteed to return zero matches regardless of
what the logs actually contained. As in REAL-INC-001, the misleading
"Payment Dependency Timeout Handling" runbook chunk was retrieved again
(retrieval ranking unchanged, out of scope for this finding), but this time
the agent's own root-cause/symptom fields did not adopt "timeout" language
-- only `failure_mechanism` did, and only because no real connection-failure
evidence was ever returned to contradict it.

## Residual classification

`schema_ambiguity_resolved`, `tool_query_contract_mismatch`,
`missing_evidence`, `semantic_grounding_gap`. The V3 schema fix worked; the
next fix needed was the agent's own tool-query construction, not the causal
schema or prompt -- this directly motivated M8.10's
`ARGUS_TOOL_QUERY_CONTRACT_V2`. See `phase-b-real-inc-003-postmortem` for
how that performed.
