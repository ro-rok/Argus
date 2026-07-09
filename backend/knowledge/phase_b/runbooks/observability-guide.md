---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-observability-guide
document_type: observability_guide
service_scope: shared
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-08"
source_provenance: "Authored for the M9 Phase B corpus directly from testbed/common/observability.py's logging formatter and call_dependency() instrumentation."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# Observability Guide: Structured Logs and Metrics

## Structured log schema

Every service emits one JSON object per log line with these fields:
`timestamp`, `level`, `service`, `request_id`, `message`, and, when
applicable, `event`, `method`, `path`, `status_code`, `duration_ms`,
`dependency`, `url`, `error`.

Two `event` values matter most for cross-service investigation:

- `"event": "http_request"` -- one per inbound request handled by this
  service. Carries `method`, `path`, `status_code` (integer), `duration_ms`.
- `"event": "dependency_call"` -- one per outbound call this service made to
  another service. Carries `dependency` (the callee's name), `method`,
  `url`, `status_code`, `duration_ms`.

## The `dependency_call` status_code field has three shapes

This is the field that most often decides between "the dependency was slow"
and "the dependency was unreachable", and it is worth reading literally:

1. **A normal HTTP status code string**, e.g. `"200"`, `"500"` -- the
   dependency responded, successfully or not.
2. **The literal string `"timeout"`** -- the call exceeded its configured
   timeout budget without any response arriving. This indicates the
   dependency was reachable but slow (or hung).
3. **The literal string `"connection_error"`** -- the call failed at the
   transport level (connection refused, connection reset, DNS failure, or
   the destination being completely unreachable) before any response could
   be awaited. This indicates the dependency process itself is down or the
   network path to it is broken, not merely slow.

These are logged as the exact string values above -- searching logs for the
literal token that matches the failure family you suspect (`timeout` vs
`connection_error`) will find the relevant lines directly; searching for a
paraphrase (e.g. "unavailable", "unreachable", "down") will not match, since
log search matches literal substrings only (see
`phase-b-incident-response-playbook` for the search-tool contract).

## Prometheus metrics

- `http_requests_total{service, endpoint, status_code}` -- inbound request
  counter.
- `http_request_errors_total{service, endpoint, status_code}` -- inbound
  4xx/5xx counter.
- `http_request_duration_seconds{service, endpoint}` -- inbound request
  latency histogram.
- `dependency_requests_total{service, dependency, status_code}` -- outbound
  call counter (status_code includes `timeout`/`connection_error` as above).
- `dependency_errors_total{service, dependency, status_code}` -- outbound
  4xx/5xx/timeout/connection_error counter.
- `dependency_duration_seconds{service, dependency}` -- outbound call
  latency histogram.

## Practical guidance

When investigating an alert, compare the alerting service's own
`http_request_errors_total`/latency against its dependencies'
`dependency_errors_total`/`dependency_duration_seconds`. A dependency whose
`status_code` label is predominantly `connection_error` is down or
unreachable; a dependency whose latency histogram has shifted upward with
few outright errors is slow but responding. These call for different
remediation paths (restart/investigate the dependency process vs. capacity
or performance triage).
