"""Deterministic confidence scoring for a completed investigation.

M7.4 confidence repair (feature wiring, not calibration)
---------------------------------------------------------
The historical `ARGUS_E2E_BASELINE_V1` run put 23 of 24 scored incidents at
exactly `0.55` confidence. Tracing the arithmetic against the pre-repair
formula explains why: `retrieval_support`/`citation_coverage` were computed by
matching the free-text `citations` list (`HypothesisResult.supporting_evidence`
-- LLM prose, e.g. "search_logs", "checkout-service: Deploy Rollback") against
*exact* `retrieved_chunks[].section` strings and tool names. Free-text prose
essentially never equals either exactly, so both components were ~always
`0.0` regardless of how well-supported the hypothesis actually was --
`0.25*tool_success_rate(=1.0) + 0.30*evidence_agreement(=1.0) == 0.55` matches
the observed collapse precisely.

The fix ties `retrieval_support`/`citation_coverage`/`evidence_agreement` to
the evidence-ID-linked `StructuredCausalHypothesis.evidence_references`
(`app.agent.investigation.causal_schemas`/`causal_grounding`) instead of
prose matching -- an assertion's evidence references either resolve to a real,
stable `evidence_id` (a retrieved chunk's `doc_id` or a tool observation) or
they don't, with no exact-string-coincidence required. `tool_success_rate`
remains a distinct *execution-reliability* signal (tools ran without error),
never conflated with *causal support* (whether the hypothesis actually drew on
that evidence). Missing required structured fields and competing
`alternative_hypotheses` explicitly reduce confidence; an ungrounded or
never-produced structured hypothesis is fail-closed penalized, never ignored.
Confidence can never *increase* merely because a structured object exists --
every structured-specific term here is either a bounded-positive support
signal computed the same way with or without a structured object, or a
strictly non-positive penalty.

Routing/threshold behavior is unchanged (see
`app.agent.investigation.routing.route_after_confidence`, which never reads
`state["confidence"]`) -- this module only changes how the *number* is
composed, never how it is used downstream.
"""

from app.domain.observation import EMPTY, FAILED, REJECTED, classify_tool_evidence


_REQUIRED_STRUCTURED_FIELDS = ("affected_component", "failure_mechanism", "causal_consequence")
_ALL_STRUCTURED_ASSERTION_FIELDS = (
    "affected_component", "failure_mechanism", "triggering_change_or_condition", "dependency_or_resource", "causal_consequence",
)


def _available_evidence_lookup(state: dict) -> dict[str, dict]:
    """Every stable evidence_id available for this incident, with enough
    detail (kind + retrieval score) to compute retrieval_support."""
    lookup: dict[str, dict] = {}
    for chunk in state.get("retrieved_chunks", []) or []:
        evidence_id = chunk.get("evidence_id")
        if evidence_id:
            lookup[evidence_id] = {"kind": "retrieval", "score": chunk.get("score", 0.0)}
    for entry in state.get("evidence", []) or []:
        evidence_id = entry.get("evidence_id")
        if evidence_id:
            lookup[evidence_id] = {"kind": "tool", "status": entry.get("status")}
    return lookup


def _structured_evidence_references(hypothesis: dict | None):
    if not hypothesis:
        return
    for field_name in _ALL_STRUCTURED_ASSERTION_FIELDS:
        assertion = hypothesis.get(field_name)
        if not assertion:
            continue
        for ref in assertion.get("evidence_references", []) or []:
            yield field_name, ref.get("evidence_id"), ref.get("relationship")
    for alt in hypothesis.get("alternative_hypotheses", []) or []:
        for ref in alt.get("evidence_references", []) or []:
            yield "alternative_hypotheses", ref.get("evidence_id"), ref.get("relationship")


def _structured_support_components(state: dict) -> tuple[float, float, float | None]:
    """Returns `(retrieval_support, citation_coverage, evidence_agreement)`
    derived from evidence-ID-linked structured references. `evidence_agreement`
    is `None` when there is no structured reference at all, signaling the
    caller to fall back to the legacy supported/contradicted-claims calc."""
    hypothesis = state.get("structured_causal_hypothesis")
    lookup = _available_evidence_lookup(state)
    refs = list(_structured_evidence_references(hypothesis))

    # A failed, rejected or empty call observed nothing, so citing it is not
    # support. A runbook section may still count towards retrieval support.
    unusable = {
        entry.get("evidence_id")
        for entry in state.get("evidence", []) or []
        if classify_tool_evidence(entry) in (FAILED, REJECTED, EMPTY)
    }
    supporting = [
        (eid, rel) for _field, eid, rel in refs if rel in ("supports", "context") and eid in lookup and eid not in unusable
    ]
    contradicting = [(eid, rel) for _field, eid, rel in refs if rel == "contradicts" and eid in lookup]

    retrieval_scores = [lookup[eid]["score"] for eid, _rel in supporting if lookup[eid]["kind"] == "retrieval"]
    retrieval_support = max(retrieval_scores, default=0.0)

    cited_ids = {eid for eid, _ in supporting} | {eid for eid, _ in contradicting}
    citation_coverage = (len(cited_ids) / len(lookup)) if lookup else 0.0

    total = len(supporting) + len(contradicting)
    evidence_agreement = (len(supporting) / total) if total else None

    return retrieval_support, citation_coverage, evidence_agreement


def _missing_fields_penalty(state: dict) -> float:
    hypothesis = state.get("structured_causal_hypothesis")
    status = state.get("structured_causal_status", "unavailable")
    if not hypothesis:
        return 1.0 if status in ("generation_failed", "unavailable") else 0.0
    missing_required = sum(1 for field in _REQUIRED_STRUCTURED_FIELDS if not (hypothesis.get(field) or {}).get("value", "").strip())
    return missing_required / len(_REQUIRED_STRUCTURED_FIELDS)


def _ambiguity_penalty(state: dict) -> float:
    hypothesis = state.get("structured_causal_hypothesis")
    if not hypothesis:
        return 0.0
    alt_count = len(hypothesis.get("alternative_hypotheses", []) or [])
    return min(1.0, alt_count / 2)


def _grounding_penalty(state: dict) -> float:
    status = state.get("structured_causal_status", "unavailable")
    if status == "ok":
        return 0.0
    if status == "grounding_invalid":
        return 0.5
    return 1.0  # "generation_failed" or "unavailable" -- no structured hypothesis was ever usable


def score_confidence(state: dict) -> tuple[float, dict]:
    if state.get("hypothesis_degraded"):
        return 0.0, {"degraded_hypothesis": True}

    retrieval_support, citation_coverage, structured_agreement = _structured_support_components(state)

    supported = state.get("supported_claims", [])
    contradicted = state.get("contradicted_claims", [])
    fallback_agreement = len(supported) / max(1, len(supported) + len(contradicted))
    evidence_agreement = structured_agreement if structured_agreement is not None else fallback_agreement

    evidence = state.get("evidence", [])
    successful = [e for e in evidence if classify_tool_evidence(e) not in (FAILED, REJECTED)]
    tool_success_rate = len(successful) / max(1, len(evidence)) if evidence else 0.0

    missing_evidence_penalty = min(1.0, len(state.get("missing_evidence", [])) / 3)
    missing_fields_penalty = _missing_fields_penalty(state)
    ambiguity_penalty = _ambiguity_penalty(state)
    grounding_penalty = _grounding_penalty(state)

    raw = (
        retrieval_support * 0.20
        + tool_success_rate * 0.15
        + evidence_agreement * 0.25
        + citation_coverage * 0.15
        - missing_evidence_penalty * 0.10
        - grounding_penalty * 0.15
        - missing_fields_penalty * 0.10
        - ambiguity_penalty * 0.10
    )
    confidence = max(0.0, min(1.0, raw))
    return confidence, {
        "retrieval_support": round(retrieval_support, 3),
        "tool_success_rate": round(tool_success_rate, 3),
        "evidence_agreement": round(evidence_agreement, 3),
        "citation_coverage": round(citation_coverage, 3),
        "missing_evidence_penalty": round(missing_evidence_penalty, 3),
        "grounding_penalty": round(grounding_penalty, 3),
        "missing_fields_penalty": round(missing_fields_penalty, 3),
        "ambiguity_penalty": round(ambiguity_penalty, 3),
        "final_confidence": round(confidence, 3),
    }
