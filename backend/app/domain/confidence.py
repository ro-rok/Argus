def score_confidence(state: dict) -> tuple[float, dict]:
    if state.get("hypothesis_degraded"):
        return 0.0, {"degraded_hypothesis": True}

    cited = set(state.get("citations", []))
    retrieval_support = max(
        (c.get("score", 0.0) for c in state.get("retrieved_chunks", []) if c.get("section") in cited),
        default=0.0,
    )
    evidence = state.get("evidence", [])
    successful = [e for e in evidence if e.get("status") != "failed"]
    tool_success_rate = len(successful) / max(1, len(evidence)) if evidence else 0.0
    supported = state.get("supported_claims", [])
    contradicted = state.get("contradicted_claims", [])
    evidence_agreement = len(supported) / max(1, len(supported) + len(contradicted))
    tool_names = {e["tool"] for e in successful}
    section_names = {c["section"] for c in state.get("retrieved_chunks", [])}
    resolvable = [c for c in cited if c in section_names or c in tool_names]
    citation_coverage = len(resolvable) / max(1, len(cited)) if cited else 0.0
    missing_evidence_penalty = min(1.0, len(state.get("missing_evidence", [])) / 3)

    raw = (
        retrieval_support * 0.20
        + tool_success_rate * 0.25
        + evidence_agreement * 0.30
        + citation_coverage * 0.15
        - missing_evidence_penalty * 0.10
    )
    confidence = max(0.0, min(1.0, raw))
    return confidence, {
        "retrieval_support": round(retrieval_support, 3),
        "tool_success_rate": round(tool_success_rate, 3),
        "evidence_agreement": round(evidence_agreement, 3),
        "citation_coverage": round(citation_coverage, 3),
        "missing_evidence_penalty": round(missing_evidence_penalty, 3),
        "final_confidence": round(confidence, 3),
    }
