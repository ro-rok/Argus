"""M7.4B (+ M7.4 final correctness closure, Item 1): deterministic, structural
evidence-grounding checks for a `StructuredCausalHypothesis` -- no LLM judge
anywhere in this module.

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

Grounding contract versions
----------------------------
`ARGUS_CAUSAL_GROUNDING_V1` (superseded, historical only): a populated
assertion was grounded by any single non-contradicting reference -- a
`context`-only reference was sufficient on its own. This weaker
interpretation is what produced the `grounding_valid` values already frozen
in the `argus-e2e-causal-comparison-v1-live-run-1` comparison bundle; those
historical values are never recomputed under the newer contract below.

`ARGUS_CAUSAL_GROUNDING_V2` (current, this module): every populated PRIMARY
causal assertion (`affected_component`, `failure_mechanism`, a populated
`triggering_change_or_condition`, a populated `dependency_or_resource`,
`causal_consequence`) must contain at least one reference with
`relationship="supports"` -- a `context`-only reference can supplement a
`supports` reference but can never ground the assertion by itself, and a
`contradicts` reference never counts as support. `alternative_hypotheses`
entries are explicitly not "primary" assertions -- they legitimately cite
`contradicts`/`context` references alone to explain why an alternative was
deprioritized, so they keep the V1 (any-non-contradicting-reference) rule,
unchanged.

This version bump only affects *future* runs (`hypothesis_generator_node`
calls this module fresh for every new incident); it is never applied
retroactively to any already-persisted record.
"""

from app.agent.investigation.causal_schemas import CausalAssertion, StructuredCausalHypothesis
from app.agent.investigation.evidence_identity import evidence_id_belongs_to_incident

GROUNDING_CONTRACT_VERSION = "ARGUS_CAUSAL_GROUNDING_V2"
HISTORICAL_GROUNDING_CONTRACT_VERSION = "ARGUS_CAUSAL_GROUNDING_V1"

_PRIMARY_ASSERTION_FIELDS = (
    "affected_component",
    "failure_mechanism",
    "triggering_change_or_condition",
    "dependency_or_resource",
    "causal_consequence",
)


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


def _validate_references(
    field_name: str, assertion: CausalAssertion, *, available_evidence_ids: set[str], incident_id: str
) -> tuple[list[str], set[str], set[str]]:
    """Shared structural checks (empty/malformed ID, duplicate ID, unknown
    ID, foreign-incident ID) common to every assertion kind. Returns
    `(errors, supports_ids, context_ids)` -- `supports_ids`/`context_ids`
    contain only references that passed every structural check; a
    `contradicts` reference is not accumulated into either set."""
    errors: list[str] = []
    seen_ids: set[str] = set()
    supports_ids: set[str] = set()
    context_ids: set[str] = set()

    for ref in assertion.evidence_references:
        if not ref.evidence_id or not ref.evidence_id.strip():
            errors.append(f"{field_name}: empty or malformed evidence_id")
            continue
        if ref.evidence_id in seen_ids:
            errors.append(f"{field_name}: duplicate evidence reference {ref.evidence_id!r}")
            continue
        seen_ids.add(ref.evidence_id)
        if ref.evidence_id not in available_evidence_ids:
            errors.append(f"{field_name}: unknown evidence_id {ref.evidence_id!r} (not present in this incident's own evidence)")
            continue
        if not evidence_id_belongs_to_incident(ref.evidence_id, incident_id=incident_id):
            errors.append(f"{field_name}: evidence_id {ref.evidence_id!r} belongs to a different incident than {incident_id!r}")
            continue
        if ref.relationship == "supports":
            supports_ids.add(ref.evidence_id)
        elif ref.relationship == "context":
            context_ids.add(ref.evidence_id)
        # "contradicts" contributes to neither set -- it never counts as support.

    return errors, supports_ids, context_ids


def _validate_primary_assertion(
    field_name: str, assertion: CausalAssertion | None, *, available_evidence_ids: set[str], incident_id: str
) -> list[str]:
    """ARGUS_CAUSAL_GROUNDING_V2: a populated primary assertion requires at
    least one `supports` reference -- `context` references may accompany it
    but can never ground the assertion on their own."""
    if assertion is None:
        return []
    errors, supports_ids, _context_ids = _validate_references(
        field_name, assertion, available_evidence_ids=available_evidence_ids, incident_id=incident_id
    )
    if assertion.value.strip() and not supports_ids:
        errors.append(
            f"{field_name}: populated primary assertion requires at least one 'supports' evidence reference "
            "(a 'context'-only or 'contradicts'-only reference does not ground it)"
        )
    return errors


def _validate_alternative_assertion(
    field_name: str, assertion: CausalAssertion | None, *, available_evidence_ids: set[str], incident_id: str
) -> list[str]:
    """Alternative hypotheses are not primary causal assertions -- they
    legitimately reference `contradicts`/`context` evidence alone to explain
    why an alternative was deprioritized, so the weaker V1
    any-non-contradicting-reference rule still applies here, unchanged."""
    if assertion is None:
        return []
    errors, supports_ids, context_ids = _validate_references(
        field_name, assertion, available_evidence_ids=available_evidence_ids, incident_id=incident_id
    )
    if assertion.value.strip() and not (supports_ids or context_ids):
        errors.append(f"{field_name}: populated assertion has no supporting/context evidence reference (a contradiction alone never counts as support)")
    return errors


def validate_causal_grounding(
    hypothesis: StructuredCausalHypothesis, *, available_evidence_ids: set[str], incident_id: str
) -> list[str]:
    """Deterministic structural grounding check (`GROUNDING_CONTRACT_VERSION`).
    Returns a list of human-readable errors; an empty list means every
    populated primary assertion has at least one valid `supports` reference,
    every populated alternative hypothesis has at least one valid
    non-contradicting reference, no duplicate/unknown/empty/foreign-incident
    evidence ID was referenced anywhere. Never a semantic/quality judgment."""
    errors: list[str] = []
    for field_name in _PRIMARY_ASSERTION_FIELDS:
        errors.extend(_validate_primary_assertion(
            field_name, getattr(hypothesis, field_name), available_evidence_ids=available_evidence_ids, incident_id=incident_id
        ))
    for index, alt in enumerate(hypothesis.alternative_hypotheses):
        errors.extend(_validate_alternative_assertion(
            f"alternative_hypotheses[{index}]", alt, available_evidence_ids=available_evidence_ids, incident_id=incident_id
        ))
    return errors
