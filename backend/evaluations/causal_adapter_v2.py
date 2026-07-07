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
   fail-closed (`contract_compatible=False`) unless the caller explicitly
   supplies `legacy_run_context`, in which case it is accepted but tracked
   as legacy/historical, never silently relabeled V2. A record whose
   metadata names an unrecognized schema/grounding/evidence-ID version is
   also fail-closed.
2. Reconstructs `StructuredCausalHypothesis(**record.structured_causal_hypothesis)`
   -- a malformed/empty value or rationale (see `causal_schemas.NonEmptyText`)
   fails Pydantic validation here, not a hand-rolled emptiness check.
3. Re-runs the shared, production-owned `validate_causal_grounding()` under
   strict `EVIDENCE_ID_SCHEMA_V2` (or `EVIDENCE_ID_SCHEMA_V1` only for a
   record explicitly accepted as legacy) -- fail-closed evidence-ID identity,
   incident ownership, inventory membership, and the frozen
   any-relationship alternative-hypothesis rule all apply here exactly as
   they do in production.

Reuses the same pure semantic-field extraction and frozen root-cause
normalization rules as V1 (`evaluations.causal_adapter._semantic_field_values`,
`evaluations.normalization`) -- the label space and matching logic are not
being re-tuned, only which evidence-ID schema and contract-version checks
gate whether a record is trusted at all.
"""

from app.agent.investigation.causal_grounding import GROUNDING_CONTRACT_VERSION, validate_causal_grounding
from app.agent.investigation.causal_schemas import STRUCTURED_CAUSAL_SCHEMA_VERSION, StructuredCausalHypothesis
from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V1, EVIDENCE_ID_SCHEMA_V2
from evaluations.causal_adapter import _ALL_SEMANTIC_FIELDS, _REQUIRED_SEMANTIC_FIELDS, _semantic_field_values
from evaluations.metric_schemas import StrictEvaluationModel
from evaluations.normalization import UNRESOLVED, load_root_cause_rules, normalize_root_cause_prediction
from evaluations.schemas import IncidentEvaluationRecord

ADAPTER_V2_RULES_VERSION = "ARGUS_CAUSAL_ADAPTER_V2"


class CausalAdapterV2Result(StrictEvaluationModel):
    predicted_root_cause_label: str
    candidate_labels: list[str]
    provenance: str  # "structured_exact" | "structured_partial" | "ambiguous" | "unresolved"
    matched_semantic_fields: list[str]
    missing_semantic_fields: list[str]
    grounding_valid: bool
    contract_compatible: bool
    contract_incompatibility_reason: str | None = None


def classify_contract_metadata(metadata: dict | None, *, legacy_run_context: str | None = None) -> tuple[bool, str | None]:
    """Returns `(compatible, reason)`. Never silently treats a metadata-less
    record as a genuine V2 record -- absence is accepted only when the
    caller explicitly supplies a known historical run context (in which case
    the record is treated as legacy/historical, not V2, by the caller). A
    record naming any unrecognized schema/grounding/evidence-ID version
    fails closed regardless of `legacy_run_context`."""
    if metadata is None:
        if legacy_run_context is not None:
            return True, f"legacy_run_context:{legacy_run_context}"
        return False, "missing_contract_metadata_no_legacy_context"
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


def _reground_v2(record: IncidentEvaluationRecord, *, treat_as_legacy: bool) -> bool:
    """Independent, defense-in-depth re-verification -- never trusts
    `record.structured_causal_status` or any cached grounding value. Always
    reconstructs the hypothesis through the real Pydantic schema (rejecting
    empty/malformed values) and re-runs the shared `validate_causal_grounding()`
    under strict V2-only evidence-ID identity, unless this specific record
    was explicitly accepted as legacy, in which case V1-compatibility mode
    is used instead (its evidence IDs may legitimately be historical
    V1-format)."""
    try:
        hypothesis = StructuredCausalHypothesis(**record.structured_causal_hypothesis)
    except Exception:
        return False
    schema_version = EVIDENCE_ID_SCHEMA_V1 if treat_as_legacy else EVIDENCE_ID_SCHEMA_V2
    errors = validate_causal_grounding(
        hypothesis, available_evidence_ids=set(record.evidence_ids), incident_id=record.incident_id,
        evidence_id_schema_version=schema_version,
    )
    return not errors


def map_to_v2_label(
    record: IncidentEvaluationRecord, *, root_cause_rules: dict | None = None, legacy_run_context: str | None = None,
) -> CausalAdapterV2Result:
    """Maps `record.structured_causal_hypothesis` to the frozen V1 exact
    root-cause label space (label space/normalization rules reused, not
    re-tuned) -- but, unlike `causal_adapter.map_to_v1_label`, fails closed
    whenever the record's contract-version metadata is missing (with no
    explicit `legacy_run_context`) or names an unsupported version. Never
    reads `record.raw_hypothesis_text`."""
    if not record.structured_causal_hypothesis:
        return _fail_closed_result(reason="no_structured_hypothesis")

    compatible, reason = classify_contract_metadata(record.structured_causal_contract_metadata, legacy_run_context=legacy_run_context)
    if not compatible:
        return _fail_closed_result(reason=reason)
    treat_as_legacy = record.structured_causal_contract_metadata is None and legacy_run_context is not None

    hypothesis = record.structured_causal_hypothesis
    field_values = _semantic_field_values(hypothesis)
    matched = [f for f in _ALL_SEMANTIC_FIELDS if f in field_values]
    missing = [f for f in _ALL_SEMANTIC_FIELDS if f not in field_values]

    semantic_text = " ".join(field_values[f] for f in _ALL_SEMANTIC_FIELDS if f in field_values)
    rules = root_cause_rules if root_cause_rules is not None else load_root_cause_rules()
    normalization_result = normalize_root_cause_prediction(semantic_text, rules=rules)

    grounding_valid = _reground_v2(record, treat_as_legacy=treat_as_legacy)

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
