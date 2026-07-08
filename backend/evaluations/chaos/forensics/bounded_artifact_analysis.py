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
"""

from __future__ import annotations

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


def bounded_search_logs_keyword_hits(evidence_trace: list[dict], keywords: tuple[str, ...]) -> list[dict]:
    """Searches each `search_logs` entry's BOUNDED `result_excerpt` for any
    of `keywords`. Never re-queries the provider or re-derives matching --
    purely reads what the M8.8 evidence-trace builder already persisted."""
    hits = []
    for entry in evidence_trace or []:
        if entry.get("tool") != "search_logs":
            continue
        excerpt = (entry.get("result_excerpt") or "").lower()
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
