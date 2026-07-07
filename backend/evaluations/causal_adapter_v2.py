"""M7.4 final contract consistency closure: `ARGUS_CAUSAL_ADAPTER_V2` --
a second, independent, deterministic, evaluation-only adapter for *future*
`StructuredCausalHypothesis` records, alongside (never replacing) the frozen
`ARGUS_CAUSAL_ADAPTER_V1` in `evaluations.causal_adapter`.

Why a second adapter rather than editing the first
-----------------------------------------------------
`evaluations.causal_adapter` (`ARGUS_CAUSAL_ADAPTER_V1`) is frozen: its
label-mapping rules, its rules hash (`adapter_rules_sha256()`), and its
behavior against the already-completed `argus-e2e-causal-comparison-v1-live-run-1`
comparison bundle must never change. This module is the "create a new
adapter version rather than modifying the frozen V1 adapter contract in
place" path for the stricter, self-describing contract this closure pass
introduces. It is not run against any live incident in this pass.

What this adapter checks independently
-----------------------------------------
Unlike a thin pass-through, `map_to_v2_label()` never merely trusts a
record's own `structured_causal_status`, any cached grounding error list, a
production-reported `grounding_valid`-shaped field, or the bare presence of
`structured_causal_hypothesis`. For every record it independently:

1. Classifies contract-version compatibility (`classify_contract_metadata()`)
   -- a record missing `structured_causal_contract_metadata` entirely is
   ALWAYS fail-closed (`contract_compatible=False`); a record whose metadata
   names an unrecognized schema/grounding/evidence-ID version is also
   fail-closed. There is no caller-supplied override of any kind -- see
   "no legacy-context escape hatch" below.
2. Reconstructs `StructuredCausalHypothesis(**record.structured_causal_hypothesis)`
   -- a malformed/empty value or rationale (see `causal_schemas.NonEmptyText`)
   fails Pydantic validation here, not a hand-rolled emptiness check.
3. Re-runs the shared, production-owned `validate_causal_grounding()` under
   strict `EVIDENCE_ID_SCHEMA_V2` -- fail-closed evidence-ID identity,
   incident ownership, inventory membership, and the frozen
   any-relationship alternative-hypothesis rule all apply here exactly as
   they do in production.

No legacy-context escape hatch
---------------------------------
An earlier version of this module accepted a metadata-less record whenever
the caller passed any non-`None` `legacy_run_context` string -- explicit, but
not trustworthy: any caller could invent an arbitrary run name and bypass the
V2 metadata requirement entirely. That parameter has been removed outright.
The clean separation is structural, not a caller-supplied flag:

    Historical, metadata-less record -> evaluations.causal_adapter
                                         (ARGUS_CAUSAL_ADAPTER_V1), which
                                         regrounds via the frozen
                                         evaluations.causal_adapter_v1_contract
                                         -- never this module.
    Self-describing V2 record        -> this module (ARGUS_CAUSAL_ADAPTER_V2).

`map_to_v2_label()` therefore always fails closed on missing metadata; there
is no parameter, flag, or string that can turn a metadata-less record into
V2-compatible output.

Reuses the same pure semantic-field extraction and frozen root-cause
normalization rules as V1 (`evaluations.causal_adapter._semantic_field_values`,
`evaluations.normalization`) -- the label space and matching logic are not
being re-tuned, only which evidence-ID schema and contract-version checks
gate whether a record is trusted at all.
"""

import hashlib

from app.agent.investigation.causal_grounding import GROUNDING_CONTRACT_VERSION, validate_causal_grounding
from app.agent.investigation.causal_schemas import STRUCTURED_CAUSAL_SCHEMA_VERSION, StructuredCausalHypothesis
from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V2
from evaluations.causal_adapter import _ALL_SEMANTIC_FIELDS, _REQUIRED_SEMANTIC_FIELDS, _semantic_field_values
from evaluations.normalization import DEFAULT_ROOT_CAUSE_RULES_PATH, UNRESOLVED, load_root_cause_rules, normalize_root_cause_prediction
from evaluations.metric_schemas import StrictEvaluationModel
from evaluations.schemas import IncidentEvaluationRecord

ADAPTER_V2_RULES_VERSION = "ARGUS_CAUSAL_ADAPTER_V2"

# Bumping this changes `adapter_v2_rules_sha256()` -- deliberately: any change
# to V2 semantic-extraction behavior, which contract-version triple this
# adapter accepts, or the grounding/evidence-ID contract it enforces is a
# rules change and must be reflected in the frozen hash, exactly like
# `causal_adapter._EXTRACTION_LOGIC_VERSION` for V1.
_ADAPTER_V2_IMPLEMENTATION_POLICY = b"|".join((
    b"causal_adapter_v2_semantic_field_extraction_v1",
    STRUCTURED_CAUSAL_SCHEMA_VERSION.encode("utf-8"),
    GROUNDING_CONTRACT_VERSION.encode("utf-8"),
    EVIDENCE_ID_SCHEMA_V2.encode("utf-8"),
))


def adapter_v2_rules_sha256() -> str:
    """Deterministic content hash binding this adapter's implementation
    policy before its first live use: the reused, frozen root-cause
    normalization rules file bytes, the accepted contract-version triple
    (structured-causal schema / grounding contract / evidence-ID schema
    versions), and a stable implementation-policy marker string -- no
    timestamp or absolute file path is included, so the hash is reproducible
    across machines and checkouts. Pinned by a frozen-hash test; changing
    what this adapter accepts or how it extracts semantic text must move
    this hash."""
    rules_bytes = DEFAULT_ROOT_CAUSE_RULES_PATH.read_bytes()
    return hashlib.sha256(rules_bytes + _ADAPTER_V2_IMPLEMENTATION_POLICY).hexdigest()


class CausalAdapterV2Result(StrictEvaluationModel):
    predicted_root_cause_label: str
    candidate_labels: list[str]
    provenance: str  # "structured_exact" | "structured_partial" | "ambiguous" | "unresolved"
    matched_semantic_fields: list[str]
    missing_semantic_fields: list[str]
    grounding_valid: bool
    contract_compatible: bool
    contract_incompatibility_reason: str | None = None


def classify_contract_metadata(metadata: dict | None) -> tuple[bool, str | None]:
    """Returns `(compatible, reason)`. Never silently treats a metadata-less
    record as a genuine V2 record -- there is no caller-supplied override of
    any kind (see the module docstring's "no legacy-context escape hatch");
    a metadata-less record is unconditionally fail-closed here. Historical
    records belong to `evaluations.causal_adapter`/`causal_adapter_v1_contract`
    instead. A record naming any unrecognized schema/grounding/evidence-ID
    version also fails closed."""
    if metadata is None:
        return False, "missing_contract_metadata"
    if metadata.get("structured_causal_schema_version") != STRUCTURED_CAUSAL_SCHEMA_VERSION:
        return False, "unsupported_structured_causal_schema_version"
    if metadata.get("grounding_contract_version") != GROUNDING_CONTRACT_VERSION:
        return False, "unsupported_grounding_contract_version"
    if metadata.get("evidence_id_schema_version") != EVIDENCE_ID_SCHEMA_V2:
        return False, "unsupported_evidence_id_schema_version"
    return True, None


def _fail_closed_result(*, reason: str) -> CausalAdapterV2Result:
    return CausalAdapterV2Result(
        predicted_root_cause_label=UNRESOLVED, candidate_labels=[], provenance="unresolved",
        matched_semantic_fields=[], missing_semantic_fields=list(_ALL_SEMANTIC_FIELDS),
        grounding_valid=False, contract_compatible=False, contract_incompatibility_reason=reason,
    )


def _reground_v2(record: IncidentEvaluationRecord) -> bool:
    """Independent, defense-in-depth re-verification -- never trusts
    `record.structured_causal_status` or any cached grounding value. Always
    reconstructs the hypothesis through the real Pydantic schema (rejecting
    empty/malformed values) and re-runs the shared `validate_causal_grounding()`
    under strict V2-only evidence-ID identity -- unconditionally; this
    module never regrounds under V1-compatibility mode (that is
    `evaluations.causal_adapter`'s job, for historical records only)."""
    try:
        hypothesis = StructuredCausalHypothesis(**record.structured_causal_hypothesis)
    except Exception:
        return False
    errors = validate_causal_grounding(
        hypothesis, available_evidence_ids=set(record.evidence_ids), incident_id=record.incident_id,
        evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2,
    )
    return not errors


def map_to_v2_label(record: IncidentEvaluationRecord, *, root_cause_rules: dict | None = None) -> CausalAdapterV2Result:
    """Maps `record.structured_causal_hypothesis` to the frozen V1 exact
    root-cause label space (label space/normalization rules reused, not
    re-tuned) -- but, unlike `causal_adapter.map_to_v1_label`, fails closed
    whenever the record's contract-version metadata is missing or names an
    unsupported version. There is no override parameter of any kind for a
    metadata-less record -- route it through `evaluations.causal_adapter`
    instead. Never reads `record.raw_hypothesis_text`."""
    if not record.structured_causal_hypothesis:
        return _fail_closed_result(reason="no_structured_hypothesis")

    compatible, reason = classify_contract_metadata(record.structured_causal_contract_metadata)
    if not compatible:
        return _fail_closed_result(reason=reason)

    hypothesis = record.structured_causal_hypothesis
    field_values = _semantic_field_values(hypothesis)
    matched = [f for f in _ALL_SEMANTIC_FIELDS if f in field_values]
    missing = [f for f in _ALL_SEMANTIC_FIELDS if f not in field_values]

    semantic_text = " ".join(field_values[f] for f in _ALL_SEMANTIC_FIELDS if f in field_values)
    rules = root_cause_rules if root_cause_rules is not None else load_root_cause_rules()
    normalization_result = normalize_root_cause_prediction(semantic_text, rules=rules)

    grounding_valid = _reground_v2(record)

    if normalization_result.predicted_label == UNRESOLVED:
        provenance = "ambiguous" if len(normalization_result.candidate_labels) > 1 else "unresolved"
    else:
        missing_required = [f for f in _REQUIRED_SEMANTIC_FIELDS if f in missing]
        provenance = "structured_partial" if missing_required else "structured_exact"

    return CausalAdapterV2Result(
        predicted_root_cause_label=normalization_result.predicted_label,
        candidate_labels=list(normalization_result.candidate_labels),
        provenance=provenance,
        matched_semantic_fields=matched,
        missing_semantic_fields=missing,
        grounding_valid=grounding_valid,
        contract_compatible=True,
        contract_incompatibility_reason=reason,
    )
