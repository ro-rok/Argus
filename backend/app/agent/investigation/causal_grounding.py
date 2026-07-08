"""M7.4B (+ M7.4 final correctness closure, Item 1; M7.4 final contract
consistency closure, Items 2-3): deterministic, structural evidence-grounding
checks for a `StructuredCausalHypothesis` -- no LLM judge anywhere in this
module.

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
`contradicts` reference never counts as support.

`alternative_hypotheses` frozen rule (final, this closure pass): a populated
alternative hypothesis is structurally referenced by at least one valid
known evidence reference of ANY relationship -- `supports`, `context`, or
`contradicts`. An alternative may remain plausible on supporting evidence, be
included as contextual background, or be listed specifically to explain that
contradictory evidence caused it to be deprioritized; a contradiction-only
alternative is therefore structurally valid (it is not thereby the chosen
root cause, nor is the contradiction reinterpreted as support -- it is only
traceably connected to the evidence explaining its disposition). This
supersedes the previous "any-non-contradicting-reference" interpretation,
under which a contradiction-only alternative incorrectly failed grounding
despite being explicitly documented as legitimate.

Evidence-ID validation (final contract consistency closure, Item 2): every
reference is checked through the fail-closed `evidence_identity.
validate_evidence_id()` before anything else -- inventory membership alone
can never make a malformed/wrong-schema/foreign-incident ID valid. Callers
must pass an explicit `evidence_id_schema_version`; there is no silent
default.

This version bump only affects *future* runs (`hypothesis_generator_node`
calls this module fresh for every new incident); it is never applied
retroactively to any already-persisted record.
"""

from app.agent.investigation.causal_schemas import CausalAssertion, StructuredCausalHypothesis, StructuredCausalHypothesisV3
from app.agent.investigation.evidence_identity import EvidenceIdSchema, validate_evidence_id

GROUNDING_CONTRACT_VERSION = "ARGUS_CAUSAL_GROUNDING_V2"
HISTORICAL_GROUNDING_CONTRACT_VERSION = "ARGUS_CAUSAL_GROUNDING_V1"

_PRIMARY_ASSERTION_FIELDS = (
    "affected_component",
    "failure_mechanism",
    "triggering_change_or_condition",
    "dependency_or_resource",
    "causal_consequence",
)

# M8.8: the Causal Contract V3 primary-field set (`symptom_component` +
# `root_cause_component` replace the single ambiguous `affected_component` --
# see `causal_schemas.py`'s V3 section docstring). This tuple, and
# `validate_causal_grounding_v3()` below, are purely additive: everything
# above this comment (`_PRIMARY_ASSERTION_FIELDS`, `validate_causal_
# grounding()`, `GROUNDING_CONTRACT_VERSION`) is unmodified, byte-for-byte,
# by this addition.
_V3_PRIMARY_ASSERTION_FIELDS = (
    "symptom_component",
    "root_cause_component",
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
    field_name: str,
    assertion: CausalAssertion,
    *,
    available_evidence_ids: set[str],
    incident_id: str,
    evidence_id_schema_version: EvidenceIdSchema,
) -> tuple[list[str], set[str], set[str], set[str]]:
    """Shared structural checks common to every assertion kind, in the
    required order: (1) fail-closed shape/schema/ownership validation via
    `validate_evidence_id()` -- a malformed or wrong-schema ID is rejected
    here regardless of whether it happens to already sit in
    `available_evidence_ids`; (2) membership in this incident's own evidence
    inventory; (3) duplicate detection. Returns `(errors, supports_ids,
    context_ids, contradicts_ids)` -- each relationship set contains only
    references that passed every structural check."""
    errors: list[str] = []
    seen_ids: set[str] = set()
    supports_ids: set[str] = set()
    context_ids: set[str] = set()
    contradicts_ids: set[str] = set()

    for ref in assertion.evidence_references:
        result = validate_evidence_id(ref.evidence_id, current_incident_id=incident_id, schema_version=evidence_id_schema_version)
        if result.status == "foreign_incident":
            errors.append(f"{field_name}: evidence_id {ref.evidence_id!r} belongs to a different incident than {incident_id!r}")
            continue
        if not result.valid:
            errors.append(f"{field_name}: empty or malformed evidence_id {ref.evidence_id!r} ({result.status})")
            continue
        if ref.evidence_id not in available_evidence_ids:
            errors.append(f"{field_name}: unknown evidence_id {ref.evidence_id!r} (not present in this incident's own evidence)")
            continue
        if ref.evidence_id in seen_ids:
            errors.append(f"{field_name}: duplicate evidence reference {ref.evidence_id!r}")
            continue
        seen_ids.add(ref.evidence_id)
        if ref.relationship == "supports":
            supports_ids.add(ref.evidence_id)
        elif ref.relationship == "context":
            context_ids.add(ref.evidence_id)
        else:
            contradicts_ids.add(ref.evidence_id)

    return errors, supports_ids, context_ids, contradicts_ids


def _validate_primary_assertion(
    field_name: str,
    assertion: CausalAssertion | None,
    *,
    available_evidence_ids: set[str],
    incident_id: str,
    evidence_id_schema_version: EvidenceIdSchema,
) -> list[str]:
    """ARGUS_CAUSAL_GROUNDING_V2: a populated primary assertion requires at
    least one `supports` reference -- `context` references may accompany it
    but can never ground the assertion on their own."""
    if assertion is None:
        return []
    errors, supports_ids, _context_ids, _contradicts_ids = _validate_references(
        field_name, assertion, available_evidence_ids=available_evidence_ids, incident_id=incident_id,
        evidence_id_schema_version=evidence_id_schema_version,
    )
    if assertion.value.strip() and not supports_ids:
        errors.append(
            f"{field_name}: populated primary assertion requires at least one 'supports' evidence reference "
            "(a 'context'-only or 'contradicts'-only reference does not ground it)"
        )
    return errors


def _validate_alternative_assertion(
    field_name: str,
    assertion: CausalAssertion | None,
    *,
    available_evidence_ids: set[str],
    incident_id: str,
    evidence_id_schema_version: EvidenceIdSchema,
) -> list[str]:
    """Frozen alternative-hypothesis rule: a populated alternative is
    structurally referenced by at least one valid evidence reference of ANY
    relationship (`supports`, `context`, or `contradicts`) -- a
    contradiction-only reference legitimately explains why the alternative
    was deprioritized and is not thereby reinterpreted as support for it."""
    if assertion is None:
        return []
    errors, supports_ids, context_ids, contradicts_ids = _validate_references(
        field_name, assertion, available_evidence_ids=available_evidence_ids, incident_id=incident_id,
        evidence_id_schema_version=evidence_id_schema_version,
    )
    if assertion.value.strip() and not (supports_ids or context_ids or contradicts_ids):
        errors.append(f"{field_name}: populated assertion has no valid evidence reference of any known relationship")
    return errors


def validate_causal_grounding(
    hypothesis: StructuredCausalHypothesis,
    *,
    available_evidence_ids: set[str],
    incident_id: str,
    evidence_id_schema_version: EvidenceIdSchema,
) -> list[str]:
    """Deterministic structural grounding check (`GROUNDING_CONTRACT_VERSION`).
    Returns a list of human-readable errors; an empty list means every
    populated primary assertion has at least one valid `supports` reference,
    every populated alternative hypothesis has at least one valid reference
    of any relationship, and no duplicate/unknown/empty/malformed/foreign-
    incident/wrong-schema evidence ID was referenced anywhere. Never a
    semantic/quality judgment.

    `evidence_id_schema_version` is mandatory and has no default -- callers
    must state explicitly whether they expect strict V2-only IDs
    (`EVIDENCE_ID_SCHEMA_V2`, used by `nodes.hypothesis_generator_node` for
    every future run) or V1-compatibility (`EVIDENCE_ID_SCHEMA_V1`, used only
    by the frozen `ARGUS_CAUSAL_ADAPTER_V1` to keep re-validating the
    historical comparison bundle's own V1-format evidence IDs identically to
    before)."""
    errors: list[str] = []
    for field_name in _PRIMARY_ASSERTION_FIELDS:
        errors.extend(_validate_primary_assertion(
            field_name, getattr(hypothesis, field_name), available_evidence_ids=available_evidence_ids, incident_id=incident_id,
            evidence_id_schema_version=evidence_id_schema_version,
        ))
    for index, alt in enumerate(hypothesis.alternative_hypotheses):
        errors.extend(_validate_alternative_assertion(
            f"alternative_hypotheses[{index}]", alt, available_evidence_ids=available_evidence_ids, incident_id=incident_id,
            evidence_id_schema_version=evidence_id_schema_version,
        ))
    return errors


def validate_causal_grounding_v3(
    hypothesis: StructuredCausalHypothesisV3,
    *,
    available_evidence_ids: set[str],
    incident_id: str,
    evidence_id_schema_version: EvidenceIdSchema,
) -> list[str]:
    """M8.8: the IDENTICAL `ARGUS_CAUSAL_GROUNDING_V2` rule `validate_causal_
    grounding()` (above, completely unmodified) enforces -- a populated
    primary field requires at least one 'supports' evidence reference; a
    populated alternative hypothesis requires at least one reference of any
    relationship -- applied to the M8.8 Causal Contract V3 field set instead
    of V2's. This calls the exact same private helper functions
    (`_validate_primary_assertion`/`_validate_alternative_assertion`) that
    `validate_causal_grounding()` calls; only the field-name list differs
    (`_V3_PRIMARY_ASSERTION_FIELDS` vs. `_PRIMARY_ASSERTION_FIELDS`). This is
    not a new or loosened grounding rule -- grounding semantics are
    unchanged; only the causal field ontology V2 asked about is clarified.

    `hypothesis.affected_component` (the legacy alias
    `structured_causal_hypothesis_v3_to_dict()` adds to the persisted dict,
    never a real field on this Pydantic model) is never separately checked
    here -- it is always a plain copy of `root_cause_component`'s
    already-grounded content, so checking it again would be redundant."""
    errors: list[str] = []
    for field_name in _V3_PRIMARY_ASSERTION_FIELDS:
        errors.extend(_validate_primary_assertion(
            field_name, getattr(hypothesis, field_name), available_evidence_ids=available_evidence_ids, incident_id=incident_id,
            evidence_id_schema_version=evidence_id_schema_version,
        ))
    for index, alt in enumerate(hypothesis.alternative_hypotheses):
        errors.extend(_validate_alternative_assertion(
            f"alternative_hypotheses[{index}]", alt, available_evidence_ids=available_evidence_ids, incident_id=incident_id,
            evidence_id_schema_version=evidence_id_schema_version,
        ))
    return errors
