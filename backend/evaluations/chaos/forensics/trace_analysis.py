"""M8.7: pure, deterministic helpers for tracing where a concept (e.g. the
word "timeout") first enters an incident's pipeline, and for checking
whether a `search_logs` tool call's *returned* evidence actually contains a
given keyword family -- as opposed to merely being present somewhere in the
underlying (never-returned, never-persisted) raw log stream.

Every function here takes plain dicts/strings already extracted from an
incident's state (however that state was obtained -- an on-disk artifact, a
persisted document, a test fixture) and returns a plain, JSON-serializable
result. No I/O, no LLM call, no network call, nothing imported from
`backend/app/`.
"""

from __future__ import annotations


def find_first_keyword_stage(pipeline_stages: list[tuple[str, str]], keywords: tuple[str, ...]) -> str | None:
    """`pipeline_stages` is an ORDERED list of `(stage_name, text)` pairs --
    order matters, this returns the first stage (by list position, not by
    any timestamp) whose text contains any of `keywords` (case-insensitive
    substring match). Returns `None` if no stage contains any keyword."""
    for stage_name, text in pipeline_stages:
        lowered = (text or "").lower()
        if any(keyword.lower() in lowered for keyword in keywords):
            return stage_name
    return None


def search_logs_keyword_match_summary(evidence: list[dict], keyword_groups: tuple[tuple[str, ...], ...]) -> list[dict]:
    """For every `search_logs` entry in `evidence`, reports whether the
    RETURNED `log_lines` (not the underlying raw, never-returned log
    stream) contain any keyword from any group. `match_count`/`log_lines`
    already reflect the provider's own query-string filtering (see
    `app.providers.observability.logs.structured.StructuredLogProvider`);
    this only re-checks the keyword families this forensic pass cares about
    against whatever the provider actually returned."""
    summaries: list[dict] = []
    for entry in evidence or []:
        if entry.get("tool") != "search_logs":
            continue
        result = entry.get("result") or {}
        log_lines = result.get("log_lines") or []
        combined = "\n".join(str(line) for line in log_lines).lower()
        hits = [keyword for group in keyword_groups for keyword in group if keyword.lower() in combined]
        summaries.append(
            {
                "evidence_id": entry.get("evidence_id"),
                "tool": entry.get("tool"),
                "query": (entry.get("tool_args") or entry.get("args") or {}).get("query"),
                "service": (entry.get("tool_args") or entry.get("args") or {}).get("service"),
                "match_count": result.get("match_count"),
                "raw_line_count": (result.get("query_provenance") or {}).get("raw_line_count"),
                "provider_source": result.get("provider_source"),
                "returned_log_line_count": len(log_lines),
                "keyword_hit_in_returned_lines": bool(hits),
                "matched_keywords": hits,
            }
        )
    return summaries


def causal_assertion_text(hypothesis: dict | None, field_name: str) -> str:
    """The plain `value` text of one field of a `StructuredCausalHypothesis`
    plain-dict, or `""` if absent/unpopulated. Mirrors the same tiny
    extraction `evaluations.chaos.scorer._assertion_text` performs, kept as
    an independent copy here so this forensic module has no dependency on
    the frozen M8.6 scorer."""
    hypothesis = hypothesis or {}
    assertion = hypothesis.get(field_name) or {}
    if not isinstance(assertion, dict):
        return ""
    return str(assertion.get("value", "") or "")


def supports_reference_evidence_ids(hypothesis: dict | None, field_name: str) -> list[str]:
    """Every evidence ID a causal assertion field cites with
    `relationship == "supports"` -- the only relationship the current
    `ARGUS_CAUSAL_GROUNDING_V2` contract accepts as actually grounding a
    populated primary field (see `causal_grounding.py`). Purely a read of
    already-persisted references; never re-derives or loosens grounding."""
    hypothesis = hypothesis or {}
    assertion = hypothesis.get(field_name) or {}
    if not isinstance(assertion, dict):
        return []
    references = assertion.get("evidence_references") or []
    return [ref.get("evidence_id") for ref in references if ref.get("relationship") == "supports" and ref.get("evidence_id")]


def index_evidence_by_id(evidence: list[dict]) -> dict[str, dict]:
    """`evidence_id -> evidence entry` lookup, for tracing a `supports`
    reference back to the exact tool call/result it points at."""
    return {entry.get("evidence_id"): entry for entry in (evidence or []) if entry.get("evidence_id")}
