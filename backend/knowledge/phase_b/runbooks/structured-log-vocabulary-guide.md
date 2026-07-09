---
contract_version: ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1
doc_id: phase-b-structured-log-vocabulary-guide
document_type: observability_guide
service_scope: shared
knowledge_category: static_operational
trust_status: trusted
version: v1
created_at: "2026-07-09"
source_provenance: "Authored for the M9.6 Phase B corpus as a supplement to phase-b-observability-guide, focused on log-search vocabulary strategy rather than the log schema itself -- not derived from any specific incident."
knowledge_time_scope: timeless
retrieval_eligible: true
---

# Structured Log Vocabulary Guide: Searching Effectively

## Log search matches literal substrings, not concepts

The log search tool available during an investigation matches the literal
text you search for, case-insensitively, against the literal text of each
log line. It does not understand synonyms, does not expand a concept into
related phrasing, and does not perform any semantic matching. Searching for
a plausible English description of a symptom (e.g. a phrase that sounds
right but never actually appears verbatim in a log line) will return zero
matches, even when highly relevant log lines exist -- they simply don't
happen to contain that exact phrasing.

The practical consequence: the most effective search queries are the
literal, structured field values services actually emit, not paraphrased
descriptions of what you expect to have happened. See
`phase-b-observability-guide` for the exact log schema fields.

## Log volume differs by failure class -- absence of a log line is itself informative

Not every degradation produces a distinctive application-level log line.
Some failure classes are best identified through metrics rather than logs,
and searching logs for a symptom that a given failure class simply doesn't
log is expected to come back empty -- that is not evidence the failure
class is absent, it is a property of what that failure class actually
emits:

- A dependency call that fails outright (unreachable, or that times out
  waiting for a response) is logged explicitly via the `dependency_call`
  event, with a `status_code` value that is literally the string
  `"connection_error"` or `"timeout"` (see `phase-b-observability-guide`).
  Searching for those exact literal tokens is far more likely to find
  relevant lines than searching for a paraphrase like "unavailable" or
  "unreachable".
- Resource contention on a service's own runtime (CPU pressure competing
  with request-handling threads) generally does **not** produce a distinct
  application-level error log line at all -- the request still completes
  successfully, just more slowly, so the only observable trace is an
  ordinary `http_request` log entry with an elevated `duration_ms`, not an
  error-shaped log line. For this failure class, `query_metrics`'s latency
  reading is a more productive signal than `search_logs`.

## Practical strategy

1. Prefer single, literal, structured-field-shaped queries (a status code
   string, an event name, a service name) over compound or paraphrased
   phrases.
2. If a plausible query returns zero matches, consider whether the
   suspected failure class is one that would even produce a log line at
   all, rather than assuming the absence of a match rules out that failure
   class -- cross-check with `query_metrics` before ruling anything out.
3. Try the exact vocabulary a service's own instrumentation is documented to
   use (see the relevant service runbook and `phase-b-observability-guide`)
   before falling back to a broader or more general phrase.
