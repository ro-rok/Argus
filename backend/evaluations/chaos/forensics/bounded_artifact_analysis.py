"""M8.9 Phase E: artifact-only forensic analysis for a completed real
incident whose `RealIncidentRunArtifact` already carries M8.8's bounded,
scrubbed `evidence_trace`/`retrieved_context_trace`/`causal_prompt_trace`
fields (e.g. REAL-INC-002) -- no MongoDB lookup needed, unlike M8.7's
REAL-INC-001 pass, which predated those fields.

Pure, deterministic functions over the artifact's own already-bounded
fields; no LLM judge, no I/O. Reuses `evaluations.chaos.forensics.
trace_analysis`'s generic helpers (`find_first_keyword_stage`,
`causal_assertion_text`, `supports_reference_evidence_ids`) unchanged where
their signature already fits a plain dict; adds new helpers specifically
for the BOUNDED evidence-trace shape (`result_excerpt` strings, never a raw
`result` dict) that `trace_analysis.search_logs_keyword_match_summary()`
cannot read directly, since it expects the raw, never-persisted shape M8.7
had to fetch from Mongo.

A miss reported by any function here does not prove the underlying,
never-persisted raw provider stream never had the content -- only that it
is not present within the bounded/scrubbed excerpt actually retained (see
each entry's own `result_truncated`/`text_truncated` flag).

M8.10 additive section (near the end of this module): tool-query-contract
observability -- whether a boolean-style query was attempted/invoked,
whether a contract rejection was observed, and whether/how the agent
retried. Same read-only, artifact-only, zero-`backend/app/`-import
discipline as everything above.
"""

from __future__ import annotations

import json

from evaluations.chaos.forensics.trace_analysis import (
    causal_assertion_text,
    find_first_keyword_stage,
    supports_reference_evidence_ids,
)

CONNECTION_FAILURE_KEYWORDS: tuple[str, ...] = (
    "connection refused",
    "connection reset",
    "connection_error",
    "connect_error",
    "connecterror",
    "unavailable",
    "unreachable",
)
TIMEOUT_KEYWORDS: tuple[str, ...] = ("timeout", "timed out", "hanging", "hang")
_BOOLEAN_QUERY_MARKERS: tuple[str, ...] = (" or ", " and ")

V3_PRIMARY_FIELDS: tuple[str, ...] = (
    "symptom_component",
    "root_cause_component",
    "failure_mechanism",
    "dependency_or_resource",
    "causal_consequence",
)


def _search_logs_returned_content(result_excerpt: str) -> str:
    """The actual RETURNED `log_lines` text of a bounded `search_logs`
    result excerpt -- never the echoed-back `query` argument or any other
    field the excerpt's JSON blob happens to contain. M8.10 finding: a
    query like "payment service unavailable" must never itself count as
    connection-failure evidence merely because the agent's own query text
    contained "unavailable" while `log_lines` was empty and `match_count`
    was 0 -- only real returned log content counts. Falls back to the whole
    excerpt only when it cannot be parsed as the expected shape (e.g.
    truncated at the character boundary -- see `result_truncated`)."""
    try:
        parsed = json.loads(result_excerpt)
    except (json.JSONDecodeError, TypeError):
        return result_excerpt
    if not isinstance(parsed, dict) or "log_lines" not in parsed:
        return result_excerpt
    return "\n".join(str(line) for line in (parsed.get("log_lines") or []))


def bounded_search_logs_keyword_hits(evidence_trace: list[dict], keywords: tuple[str, ...]) -> list[dict]:
    """Searches each `search_logs` entry's BOUNDED, ACTUALLY-RETURNED
    `log_lines` content for any of `keywords` (see `_search_logs_returned_
    content()`). Never re-queries the provider or re-derives matching --
    purely reads what the M8.8 evidence-trace builder already persisted."""
    hits = []
    for entry in evidence_trace or []:
        if entry.get("tool") != "search_logs":
            continue
        excerpt = _search_logs_returned_content(entry.get("result_excerpt") or "").lower()
        matched = [keyword for keyword in keywords if keyword in excerpt]
        hits.append(
            {
                "evidence_id": entry.get("evidence_id"),
                "tool_args": entry.get("tool_args"),
                "result_truncated": entry.get("result_truncated"),
                "matched_keywords": matched,
                "keyword_hit": bool(matched),
            }
        )
    return hits


def detect_boolean_style_queries(evidence_trace: list[dict]) -> list[dict]:
    """Flags `search_logs` calls whose `query` tool arg uses natural-
    language boolean phrasing (" OR "/" AND "). `StructuredLogProvider.
    search_logs()` does plain literal substring matching, never boolean
    parsing (unchanged by this milestone) -- a query written this way can
    structurally never match multi-term content. Detection only."""
    flagged = []
    for entry in evidence_trace or []:
        if entry.get("tool") != "search_logs":
            continue
        query = str((entry.get("tool_args") or {}).get("query", "")).lower()
        if any(marker in f" {query} " for marker in _BOOLEAN_QUERY_MARKERS):
            flagged.append({"evidence_id": entry.get("evidence_id"), "query": (entry.get("tool_args") or {}).get("query")})
    return flagged


def timeout_first_appeared_in(
    retrieved_context_trace: list[dict], evidence_trace: list[dict], hypothesis_v3: dict | None
) -> str | None:
    """Ordered pipeline: retrieved_context -> evidence -> structured_causal
    _hypothesis_v3 (matches the real graph node order: `retrieve_context_
    node` runs before `gather_evidence_node`/`hypothesis_generator_node`).
    Reuses `find_first_keyword_stage()` unchanged."""
    retrieved_text = "\n".join(chunk.get("text_excerpt", "") for chunk in (retrieved_context_trace or []))
    evidence_text = "\n".join(entry.get("result_excerpt", "") for entry in (evidence_trace or []))
    v3_text = " ".join(causal_assertion_text(hypothesis_v3, field) for field in V3_PRIMARY_FIELDS)
    stages = [
        ("retrieved_context", retrieved_text),
        ("evidence", evidence_text),
        ("structured_causal_hypothesis_v3", v3_text),
    ]
    return find_first_keyword_stage(stages, TIMEOUT_KEYWORDS)


def index_bounded_evidence_by_id(evidence_trace: list[dict], retrieved_context_trace: list[dict]) -> dict[str, dict]:
    """`evidence_id -> {kind, excerpt}` lookup across both bounded trace
    lists -- the artifact-only replacement for M8.7's Mongo-sourced
    `index_evidence_by_id()` (which expected the raw, never-persisted
    evidence shape)."""
    index: dict[str, dict] = {}
    for entry in evidence_trace or []:
        evidence_id = entry.get("evidence_id")
        if evidence_id:
            index[evidence_id] = {"kind": "tool", "excerpt": entry.get("result_excerpt", "")}
    for chunk in retrieved_context_trace or []:
        evidence_id = chunk.get("evidence_id")
        if evidence_id:
            index[evidence_id] = {"kind": "retrieval", "excerpt": chunk.get("text_excerpt", "")}
    return index


def resolve_v3_supports_references(
    hypothesis_v3: dict | None, evidence_trace: list[dict], retrieved_context_trace: list[dict]
) -> dict[str, list[dict]]:
    """For each V3 primary field, resolves its `supports` evidence IDs to
    the BOUNDED excerpt content the artifact actually retains. Structural
    validity of each reference (a real, known, correctly-namespaced
    evidence ID) was already established at generation time by
    `validate_causal_grounding_v3()` -- reflected in `structured_causal_
    status_v3`, never re-derived here. This only surfaces WHAT each
    reference points at, for a semantic-relevance read."""
    index = index_bounded_evidence_by_id(evidence_trace, retrieved_context_trace)
    resolved: dict[str, list[dict]] = {}
    for field in V3_PRIMARY_FIELDS:
        supports_ids = supports_reference_evidence_ids(hypothesis_v3, field)
        resolved[field] = [
            {"evidence_id": evidence_id, **index.get(evidence_id, {"kind": "unresolved", "excerpt": ""})} for evidence_id in supports_ids
        ]
    return resolved


# ---------------------------------------------------------------------------
# M8.10: tool-query-contract observability. Nothing above this comment is
# modified -- these are new, additive functions answering the six Phase F
# questions from an artifact's own bounded `evidence_trace` (never Mongo,
# never a re-run). "tool_query_contract_rejected" is duplicated here as a
# plain string literal, not imported from `app.agent.investigation.
# tool_query_contract` -- this package has zero import dependency on
# `backend/app/` (see test_chaos_forensics_isolation.py), mirroring how
# CAUSAL_CONTRACT_V2/V3 are duplicated in evaluations/chaos/schemas.py rather
# than imported from app.agent.investigation.causal_schemas.
# ---------------------------------------------------------------------------

TOOL_QUERY_CONTRACT_REJECTED_STATUS = "tool_query_contract_rejected"


def boolean_style_query_attempted(evidence_trace: list[dict]) -> bool:
    """True if the agent ever CALLED search_logs with boolean-style "OR"/
    "AND" phrasing in its `query` argument, regardless of whether that call
    was invoked against the provider or rejected by the tool-query
    contract. Reuses `detect_boolean_style_queries()` unchanged."""
    return bool(detect_boolean_style_queries(evidence_trace))


def boolean_style_query_invoked(evidence_trace: list[dict]) -> bool:
    """True only if a boolean-style query actually reached the provider
    (`status == "ok"`) -- distinct from merely being attempted. This is the
    key M8.10 measurement: REAL-INC-002 (pre-M8.10) has this `True` (no
    contract enforcement existed yet); a successful M8.10 run is expected to
    have this `False` regardless of `boolean_style_query_attempted`."""
    flagged_ids = {item["evidence_id"] for item in detect_boolean_style_queries(evidence_trace)}
    return any(entry.get("evidence_id") in flagged_ids and entry.get("status") == "ok" for entry in (evidence_trace or []))


def contract_rejection_events(evidence_trace: list[dict]) -> list[dict]:
    """Every bounded evidence-trace entry the ARGUS_TOOL_QUERY_CONTRACT_V2
    validator rejected, in the same (chronological, never reordered) order
    `build_evidence_trace()` already persists them in."""
    return [
        {"evidence_id": entry.get("evidence_id"), "tool_args": entry.get("tool_args"), "result_excerpt": entry.get("result_excerpt")}
        for entry in (evidence_trace or [])
        if entry.get("status") == TOOL_QUERY_CONTRACT_REJECTED_STATUS
    ]


def contract_rejection_observed(evidence_trace: list[dict]) -> bool:
    return bool(contract_rejection_events(evidence_trace))


def agent_retry_search_logs_calls_after_rejection(evidence_trace: list[dict]) -> list[dict]:
    """Every `search_logs` call appearing AFTER the FIRST contract
    rejection in the bounded trace's own persisted (chronological) order --
    includes both a retried-and-accepted and a retried-and-rejected-again
    attempt, so a caller can tell "the agent tried again" from "the retry
    itself was also a valid literal query"."""
    entries = evidence_trace or []
    first_rejection_index = next((i for i, entry in enumerate(entries) if entry.get("status") == TOOL_QUERY_CONTRACT_REJECTED_STATUS), None)
    if first_rejection_index is None:
        return []
    return [
        {"evidence_id": entry.get("evidence_id"), "query": (entry.get("tool_args") or {}).get("query"), "status": entry.get("status")}
        for entry in entries[first_rejection_index + 1 :]
        if entry.get("tool") == "search_logs"
    ]


def agent_retry_observed(evidence_trace: list[dict]) -> bool:
    return bool(agent_retry_search_logs_calls_after_rejection(evidence_trace))


def first_retry_query_after_rejection(evidence_trace: list[dict]) -> str | None:
    """The first (chronologically earliest) `search_logs` query text the
    agent issued after its first contract rejection, or `None` if it never
    retried. A single representative value for the `retry_query_used`
    forensic field -- `agent_retry_search_logs_calls_after_rejection()`
    above exposes the complete list when more than one retry happened."""
    for retry in agent_retry_search_logs_calls_after_rejection(evidence_trace):
        if retry.get("query"):
            return retry["query"]
    return None


def semantic_relevance_heuristic(field_value: str, supports_excerpts: list[dict]) -> bool:
    """A deterministic, evaluator-owned heuristic -- NOT authoritative and
    NOT a grounding-semantics change (grounding itself never calls this) --
    checking whether any sufficiently distinctive word (>=4 chars) from the
    assertion's own value appears in at least one of its cited `supports`
    excerpts. `True` is weak positive evidence of relevance; `False` flags
    a candidate semantic-grounding gap worth a human read, exactly like
    M8.7's finding for REAL-INC-001's `failure_mechanism`/`list_recent_
    deploys` mismatch (structurally valid, semantically irrelevant)."""
    words = [word for word in field_value.lower().replace("-", " ").split() if len(word) >= 4]
    if not words:
        return False
    combined_excerpts = " ".join(entry.get("excerpt", "") for entry in supports_excerpts).lower()
    return any(word in combined_excerpts for word in words)
