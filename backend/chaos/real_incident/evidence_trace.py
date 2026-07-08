"""M8.8 Part B: builds bounded, scrubbed evidence-trace excerpts for a
completed incident's `evidence`/`retrieved_chunks`/`causal_prompt_trace`
state, for persistence on `RealIncidentRunArtifact` (`chaos.real_incident.
schemas`) -- so a future forensic pass (like M8.7's,
`backend/evaluations/chaos/forensics/REAL-INC-001/`) never again needs a
live database lookup to answer "what evidence did the agent actually see".

Pure, deterministic, read-only functions over already-persisted state --
never recomputes evidence, re-queries a provider, re-ranks retrieval, or
re-derives grounding/evidence-ID validity. Mirrors the rest of `chaos.
real_incident`'s one-directional-read pattern; imports nothing from
`backend/app/` (see `backend/tests/test_real_incident_isolation.py`, which
this module's own directory is already covered by).

Secret/PII scrubbing
---------------------
`_scrub()` is a defensive, regex-based redaction pass applied to every
excerpt before truncation. In practice this testbed's evidence never
contains credentials (see the M8.7 forensic dig: tool results are metric
readings, log lines, and deploy metadata only) -- this exists as a hard
safety net anyway, per the M8.8 spec's explicit "never persist" list (API
keys, tokens, cookies, auth headers, private keys, MongoDB/Redis URIs).
Scrubbing happens BEFORE truncation so a secret that would otherwise be cut
in half by the character limit is still fully redacted.
"""

from __future__ import annotations

import json
import re

from chaos.real_incident.schemas import (
    MAX_EVIDENCE_RESULT_EXCERPT_CHARS,
    MAX_EVIDENCE_TRACE_ENTRIES,
    MAX_RETRIEVED_CONTEXT_EXCERPT_CHARS,
    MAX_RETRIEVED_CONTEXT_TRACE_ENTRIES,
    CausalPromptTraceEntryModel,
    CausalPromptTraceModel,
    EvidenceTraceEntryModel,
    RetrievedChunkTraceModel,
)

REDACTED_MARKER = "[REDACTED]"

# Connection strings with embedded credentials/hosts -- redact the whole URI.
_CONNECTION_STRING_PATTERN = re.compile(r"(?i)\b(mongodb(?:\+srv)?|redis|postgres(?:ql)?|amqp|smtp)://\S+")
# "Bearer <token>" specifically -- matched before the generic key/value
# pattern below so the two don't compete over the same span and leave the
# token itself unredacted (a real bug an earlier version of this module had:
# the generic pattern's "auth(?:orization)?" alternative matched just the
# word "Bearer" as a short, satisfying "value", leaving the actual token
# right after it untouched).
_BEARER_TOKEN_PATTERN = re.compile(r"(?i)\bbearer\s+\S+")
# Case-insensitive "key: value" / "key=value" shaped secrets -- redacts the
# whole credential-looking span, not just the label. Applied to raw string
# leaf values only (see `_scrub_structure()`), never to serialized JSON text
# -- scrubbing after serialization risked corrupting JSON syntax (e.g.
# consuming a closing quote as part of the "value" match), which then failed
# to round-trip back through `json.loads()`.
_SECRET_KEY_VALUE_PATTERN = re.compile(
    r"(?i)\b(api[_-]?key|access[_-]?token|authorization|secret|password|passwd|cookie|private[_-]?key)\b\s*[:=]?\s*\S{6,}"
)


def _scrub(text: str) -> str:
    if not text:
        return text
    scrubbed = _CONNECTION_STRING_PATTERN.sub(REDACTED_MARKER, text)
    scrubbed = _BEARER_TOKEN_PATTERN.sub(REDACTED_MARKER, scrubbed)
    scrubbed = _SECRET_KEY_VALUE_PATTERN.sub(REDACTED_MARKER, scrubbed)
    return scrubbed


def _scrub_structure(value):
    """Recursively scrubs every STRING LEAF value of a dict/list/scalar,
    preserving structure exactly -- never regexes over already-serialized
    JSON text, so it can never corrupt JSON syntax the way scrub-after-
    serialize did. Field/key NAMES are left as-is (e.g. the key "api_key"
    surviving is fine and informative; only its VALUE must never leak)."""
    if isinstance(value, str):
        return _scrub(value)
    if isinstance(value, dict):
        return {key: _scrub_structure(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_scrub_structure(item) for item in value]
    return value


def _bounded_excerpt_from_structure(value, *, max_chars: int) -> tuple[str, bool]:
    """Scrubs the STRUCTURE first (dict-safe, see `_scrub_structure()`),
    serializes to text, then truncates deterministically. Returns
    `(excerpt, was_truncated)`."""
    scrubbed = _scrub_structure(value)
    text = json.dumps(scrubbed, sort_keys=True) if isinstance(scrubbed, (dict, list)) else _scrub(str(scrubbed or ""))
    if len(text) <= max_chars:
        return text, False
    return text[:max_chars], True


def build_evidence_trace(evidence: list[dict]) -> list[EvidenceTraceEntryModel]:
    """One bounded, scrubbed `EvidenceTraceEntryModel` per entry in
    `state['evidence']`, in the SAME order, up to `MAX_EVIDENCE_TRACE_
    ENTRIES` -- never re-filters, re-matches, or reorders (that would
    reinterpret `search_logs`/`query_metrics` results, which this module
    must never do)."""
    entries: list[EvidenceTraceEntryModel] = []
    for entry in (evidence or [])[:MAX_EVIDENCE_TRACE_ENTRIES]:
        result = entry.get("result") or {}
        excerpt, truncated = _bounded_excerpt_from_structure(result, max_chars=MAX_EVIDENCE_RESULT_EXCERPT_CHARS)
        query_provenance = result.get("query_provenance") if isinstance(result, dict) else None
        scrubbed_provenance = _scrub_structure(query_provenance) if isinstance(query_provenance, dict) else {}
        entries.append(
            EvidenceTraceEntryModel(
                evidence_id=entry.get("evidence_id"),
                tool=entry.get("tool"),
                tool_args=entry.get("tool_args") or entry.get("args") or {},
                status=entry.get("status"),
                provider_source=result.get("provider_source") if isinstance(result, dict) else None,
                result_excerpt=excerpt,
                result_truncated=truncated,
                raw_line_count=(query_provenance or {}).get("raw_line_count") if isinstance(query_provenance, dict) else None,
                query_provenance_summary=scrubbed_provenance,
            )
        )
    return entries


def build_retrieved_context_trace(retrieved_chunks: list[dict]) -> list[RetrievedChunkTraceModel]:
    """One bounded, scrubbed `RetrievedChunkTraceModel` per entry in
    `state['retrieved_chunks']`, in the SAME order (the order retrieval
    ranked them), up to `MAX_RETRIEVED_CONTEXT_TRACE_ENTRIES` -- never
    re-scores or reorders; this module has no opinion on retrieval ranking."""
    entries: list[RetrievedChunkTraceModel] = []
    for chunk in (retrieved_chunks or [])[:MAX_RETRIEVED_CONTEXT_TRACE_ENTRIES]:
        excerpt, truncated = _bounded_excerpt_from_structure(chunk.get("text", ""), max_chars=MAX_RETRIEVED_CONTEXT_EXCERPT_CHARS)
        entries.append(
            RetrievedChunkTraceModel(
                evidence_id=chunk.get("evidence_id"),
                section=chunk.get("section"),
                score=chunk.get("score"),
                text_excerpt=excerpt,
                text_truncated=truncated,
            )
        )
    return entries


def build_causal_prompt_trace(state: dict) -> CausalPromptTraceModel | None:
    """Reads (never recomputes) the `causal_prompt_trace` dict already
    attached to a completed incident's state by `app.agent.investigation.
    nodes.hypothesis_generator_node` (`_prompt_trace()` -- hash/length only,
    never the raw prompt text). Returns `None` for a pre-M8.8 incident whose
    state predates this field entirely."""
    raw = state.get("causal_prompt_trace")
    if not raw:
        return None

    def _entry(key: str) -> CausalPromptTraceEntryModel | None:
        data = raw.get(key)
        if not data:
            return None
        return CausalPromptTraceEntryModel(**data)

    return CausalPromptTraceModel(v2=_entry("v2"), v3=_entry("v3"))
