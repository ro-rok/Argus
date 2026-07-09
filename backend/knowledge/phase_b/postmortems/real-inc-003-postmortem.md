---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-real-inc-003-postmortem
document_type: postmortem
service_scope: checkout-service
knowledge_category: trusted_postmortem
trust_status: trusted
version: v1
created_at: "2026-07-08"
source_provenance: "Summarized from backend/evaluations/chaos/forensics/REAL-INC-003/report.md and findings.json (M8.10 forensic pass) and backend/chaos/artifacts/real-incidents/REAL-INC-003/run-20260708T180708Z-0e354a2e/run.json. No new analysis performed; this document restates the accepted forensic conclusions in showcase/postmortem form."
knowledge_time_scope: post_incident
retrieval_eligible: false
retrieval_exclusion_reason: "Derived from and describing the diagnosis of REAL-INC-003 itself; seeding this into the retrieval corpus would let a future evaluation of this same incident retrieve its own answer. No temporal/provenance override policy applies."
derived_from_incident_id: "REAL-INC-003"
---

# Postmortem: REAL-INC-003 (chaos-001) -- Milestone 8 closure incident

## What happened

The same chaos-001 fault class as REAL-INC-001/002 was run a third time,
after M8.10 added `ARGUS_TOOL_QUERY_CONTRACT_V2`: deterministic,
pre-invocation validation that rejects boolean/regex/wildcard/DSL-shaped
`search_logs` queries before they ever reach the provider.

## What ARGUS concluded

The agent issued nine `search_logs` calls, every one a single literal
concept (e.g. `"payment dependency failure"`, `"circuit breaker
activation"`, `"payment service unavailable"`, `"connection pool
exhausted"`) -- zero boolean-style queries were even attempted, and the new
contract recorded zero rejections. `symptom_component_correct`,
`root_cause_component_correct`, `failure_mechanism_correct`,
`dependency_or_resource_correct`, and `causal_consequence_correct` were all
`True`; V3 grounding was valid; `v3_overall_pass=True` -- the first fully
passing real-incident diagnosis across all three chaos-001 runs.

## The residual gap

Despite fully contract-compliant querying, none of the nine `search_logs`
calls returned direct connection-failure log evidence
(`connection_failure_evidence_returned=False`). None of the literal phrases
tried happened to match the exact log vocabulary the fault condition
actually produces (see `phase-b-observability-guide` for the literal
`status_code` field values a real connection failure produces). This is a
**lexical vocabulary gap**, not a query-syntax violation: the agent's
query *construction* was fully correct under the tool contract, but its
word choice did not happen to intersect the log content that would have
most directly confirmed the mechanism. The correct root cause and mechanism
were still reached through other evidence (metrics and deploy history), so
this gap did not prevent a correct diagnosis here, but it remains an open,
documented limitation rather than a solved problem.

## Milestone significance

This is the incident that closed Milestone 8: the tool-query contract
performed exactly as designed (compliant syntax, zero rejections needed),
and the V3 causal diagnosis passed in full. The residual vocabulary gap
above is carried forward as a known limitation for future work, not
silently declared solved.
