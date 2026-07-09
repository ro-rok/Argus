---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-incident-response-playbook
document_type: incident_response_playbook
service_scope: shared
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-08"
source_provenance: "Authored for the M9 Phase B corpus as general on-call investigation guidance; the search_logs contract section is drawn directly from app/agent/investigation/tool_query_contract.py's ARGUS_TOOL_QUERY_CONTRACT_V2 (read, not modified, for this document)."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# Incident Response Playbook

## 1. Read the alert, don't assume it

An alert names the service whose symptoms were observed (elevated error
rate, failing requests). It does not by itself tell you which component
actually failed. Treat "which service is alerting" and "which component is
the root cause" as two separate questions from the start, especially for
any service with a synchronous dependency (see `phase-b-dependency-map`).

## 2. Gather evidence before hypothesizing

- Check metrics for the alerting service (error rate, latency) *and* for
  each of its direct synchronous dependencies over the same time window.
- Check recent deploys for the alerting service and its dependencies --
  a recent deploy is a plausible cause but not a confirmed one until
  corroborated by logs/metrics.
- Search logs for concrete, literal evidence of the failure mode you
  suspect (see the search-tool contract below).

## 3. `search_logs` query contract

`search_logs`'s `query` argument is matched as a **case-insensitive literal
substring** against raw log lines. It does not support boolean operators
(`OR`/`AND`), regex or pipe syntax, parentheses, wildcards, or
`field:value` query-DSL syntax. Search exactly one literal concept per
call; if several alternative log phrases are plausible, issue separate
calls for each rather than combining them with `OR`. A query that does not
match is evidence the searched-for literal string was absent from that
window's returned lines -- it is not proof the underlying condition never
occurred, since a different literal phrasing (or the exact field-value
strings documented in `phase-b-observability-guide`) may be the one that
would actually match.

## 4. Validate before proposing action

A hypothesis is only as strong as the evidence it cites. Prefer evidence
that is semantically specific to the claim being made (e.g. a dependency's
own error-rate/latency metric, or a log line naming the exact failure mode)
over evidence that is merely consistent with many explanations (e.g. "the
alerting service's error rate is high" supports almost any downstream
hypothesis and should not be treated as if it uniquely confirms one).

## 5. Confirm recovery, don't assume it

After remediation, re-check the same metric/window that triggered the
alert for a sustained healthy period before declaring the incident
resolved -- see `phase-b-recovery-verification-guide`.
