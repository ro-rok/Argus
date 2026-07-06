"""M7.4B: deterministic, structural evidence-grounding checks for a
`StructuredCausalHypothesis` -- no LLM judge anywhere in this module.

Stable evidence IDs are assigned at the source and stored directly inside the
already-persisted `retrieved_chunks`/`evidence` list entries (see
`nodes.retrieve_context_node`/`nodes.gather_evidence_node`), so they survive
graph-state serialization, Redis checkpointing, Mongo persistence, and
evaluation-record construction without any new top-level state field.

`evaluations.causal_adapter` re-imports and re-runs
`validate_causal_grounding()` directly (one-directional read, same pattern as
`evaluations.corpus` reading `retrieval.chunk_by_section`) so grounding
validity is a single, shared, deterministic implementation -- never
re-derived independently by the evaluation package.
"""

from app.agent.investigation.causal_schemas import CausalAssertion, StructuredCausalHypothesis


def collect_evidence_ids(state: dict) -> set[str]:
    """Every stable evidence ID available for this incident's own state --
    scoped by construction to this incident/thread, since it is built from
    that state's own `retrieved_chunks`/`evidence` lists only."""
    ids: set[str] = set()
    for chunk in state.get("retrieved_chunks", []) or []:
        evidence_id = chunk.get("evidence_id")
        if evidence_id:
            ids.add(evidence_id)
    for entry in state.get("evidence", []) or []:
        evidence_id = entry.get("evidence_id")
        if evidence_id:
            ids.add(evidence_id)
    return ids


def _validate_assertion(field_name: str, assertion: CausalAssertion | None, *, available_evidence_ids: set[str]) -> list[str]:
    if assertion is None:
        return []
    errors: list[str] = []

    seen_ids: set[str] = set()
    supporting_count = 0
    for ref in assertion.evidence_references:
        if ref.evidence_id in seen_ids:
            errors.append(f"{field_name}: duplicate evidence reference {ref.evidence_id!r}")
            continue
        seen_ids.add(ref.evidence_id)
        if ref.evidence_id not in available_evidence_ids:
            errors.append(f"{field_name}: unknown evidence_id {ref.evidence_id!r} (not present in this incident's own evidence)")
            continue
        if ref.relationship != "contradicts":
            supporting_count += 1

    if assertion.value.strip() and supporting_count == 0:
        errors.append(f"{field_name}: populated assertion has no supporting/context evidence reference (a contradiction alone never counts as support)")

    return errors


def validate_causal_grounding(
    hypothesis: StructuredCausalHypothesis, *, available_evidence_ids: set[str], incident_id: str
) -> list[str]:
    """Deterministic structural grounding check. Returns a list of
    human-readable errors; an empty list means every populated assertion is
    grounded. Never a semantic/quality judgment -- purely: does every
    referenced evidence_id exist for this incident, are there no duplicate
    references inside one assertion, and does every populated field have at
    least one non-contradicting supporting reference."""
    errors: list[str] = []
    for field_name in ("affected_component", "failure_mechanism", "causal_consequence"):
        errors.extend(_validate_assertion(field_name, getattr(hypothesis, field_name), available_evidence_ids=available_evidence_ids))
    for field_name in ("triggering_change_or_condition", "dependency_or_resource"):
        errors.extend(_validate_assertion(field_name, getattr(hypothesis, field_name), available_evidence_ids=available_evidence_ids))
    for index, alt in enumerate(hypothesis.alternative_hypotheses):
        errors.extend(_validate_assertion(f"alternative_hypotheses[{index}]", alt, available_evidence_ids=available_evidence_ids))
    return errors
