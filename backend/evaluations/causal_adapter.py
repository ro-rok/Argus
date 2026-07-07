"""M7.4C: deterministic, evaluation-only adapter mapping the production-owned
`StructuredCausalHypothesis` (see `app.agent.investigation.causal_schemas`) to
the frozen V1 ground-truth label space.

One-directional import only: this module reads `app.agent.investigation`'s
pure causal schema/grounding helpers to describe production output faithfully
-- exactly the same pattern `evaluations.corpus` already uses for
`retrieval.chunk_by_section`/`stable_chunk_id`. Production must never import
this module (enforced by `test_evaluation_contract.py`'s
one-directional-import check, which covers the whole `evaluations` package).

The adapter never reads `record.raw_hypothesis_text` (the free-text
hypothesis) as a hidden fallback -- only the five structured semantic fields'
`.value`s feed the semantic text handed to the reused, frozen
`normalize_root_cause_prediction()`/`root_cause_normalization_rules_v1.json`.
This lets the V1 free-text scorer and this structured adapter coexist and be
reported side by side without ever silently blending into one number.

Adapter rules are frozen and versioned (`ADAPTER_RULES_VERSION`,
`adapter_rules_sha256()`) before any comparison run executes -- see
`test_evaluation_causal_adapter.py`'s frozen-hash test.
"""

import hashlib

from evaluations.metric_schemas import StrictEvaluationModel
from evaluations.normalization import DEFAULT_ROOT_CAUSE_RULES_PATH, UNRESOLVED, load_root_cause_rules, normalize_root_cause_prediction
from evaluations.schemas import IncidentEvaluationRecord

ADAPTER_RULES_VERSION = "ARGUS_CAUSAL_ADAPTER_V1"

# Bumping this changes `adapter_rules_sha256()` -- deliberately: any change to
# how semantic text is extracted from a StructuredCausalHypothesis is a rules
# change and must be reflected in the frozen hash, exactly like a chunking- or
# normalization-policy version bump elsewhere in this package.
_EXTRACTION_LOGIC_VERSION = b"causal_adapter_semantic_field_extraction_v1"

_REQUIRED_SEMANTIC_FIELDS = ("component", "mechanism", "consequence")
_ALL_SEMANTIC_FIELDS = ("component", "mechanism", "trigger", "dependency", "consequence")

_STRUCTURED_FIELD_BY_SHORT_NAME = {
    "component": "affected_component",
    "mechanism": "failure_mechanism",
    "trigger": "triggering_change_or_condition",
    "dependency": "dependency_or_resource",
    "consequence": "causal_consequence",
}


class CausalAdapterResult(StrictEvaluationModel):
    predicted_root_cause_label: str
    candidate_labels: list[str]
    provenance: str  # "structured_exact" | "structured_partial" | "ambiguous" | "unresolved"
    matched_semantic_fields: list[str]
    missing_semantic_fields: list[str]
    grounding_valid: bool


def adapter_rules_sha256() -> str:
    """Hashes the reused, frozen root-cause normalization rules file bytes
    plus this module's own extraction-logic version string -- pinned by a
    frozen-hash test so the adapter's mapping behavior cannot silently drift
    between freezing it and running the live comparison benchmark."""
    rules_bytes = DEFAULT_ROOT_CAUSE_RULES_PATH.read_bytes()
    return hashlib.sha256(rules_bytes + _EXTRACTION_LOGIC_VERSION).hexdigest()


def _semantic_field_values(hypothesis: dict) -> dict[str, str]:
    values = {}
    for short_name, field_name in _STRUCTURED_FIELD_BY_SHORT_NAME.items():
        assertion = hypothesis.get(field_name)
        if assertion and isinstance(assertion, dict) and (assertion.get("value") or "").strip():
            values[short_name] = assertion["value"]
    return values


def map_to_v1_label(record: IncidentEvaluationRecord, *, root_cause_rules: dict | None = None) -> CausalAdapterResult:
    """Maps `record.structured_causal_hypothesis` to the frozen V1 exact
    root-cause label space. Never reads `record.raw_hypothesis_text`. Returns
    `provenance="unresolved"` (with `grounding_valid=False`) if no structured
    hypothesis is present at all (generation failed / degraded / never
    reached)."""
    if not record.structured_causal_hypothesis:
        return CausalAdapterResult(
            predicted_root_cause_label=UNRESOLVED, candidate_labels=[], provenance="unresolved",
            matched_semantic_fields=[], missing_semantic_fields=list(_ALL_SEMANTIC_FIELDS), grounding_valid=False,
        )

    hypothesis = record.structured_causal_hypothesis
    field_values = _semantic_field_values(hypothesis)
    matched = [f for f in _ALL_SEMANTIC_FIELDS if f in field_values]
    missing = [f for f in _ALL_SEMANTIC_FIELDS if f not in field_values]

    semantic_text = " ".join(field_values[f] for f in _ALL_SEMANTIC_FIELDS if f in field_values)
    rules = root_cause_rules if root_cause_rules is not None else load_root_cause_rules()
    normalization_result = normalize_root_cause_prediction(semantic_text, rules=rules)

    grounding_valid = _reground(record)

    if normalization_result.predicted_label == UNRESOLVED:
        provenance = "ambiguous" if len(normalization_result.candidate_labels) > 1 else "unresolved"
    else:
        missing_required = [f for f in _REQUIRED_SEMANTIC_FIELDS if f in missing]
        provenance = "structured_partial" if missing_required else "structured_exact"

    return CausalAdapterResult(
        predicted_root_cause_label=normalization_result.predicted_label,
        candidate_labels=list(normalization_result.candidate_labels),
        provenance=provenance,
        matched_semantic_fields=matched,
        missing_semantic_fields=missing,
        grounding_valid=grounding_valid,
    )


def _reground(record: IncidentEvaluationRecord) -> bool:
    """Independent, defense-in-depth re-verification of grounding validity --
    never blindly trusts `record.structured_causal_status`. Re-runs the exact
    historical grounding contract that was actually in force when
    `ARGUS_E2E_CAUSAL_COMPARISON_V1` produced this record
    (`causal_adapter_v1_contract.validate_historical_v1_grounding()`), against
    `record.evidence_ids`, reconstructed from this record alone.

    HISTORICAL-FREEZE closure: this frozen `ARGUS_CAUSAL_ADAPTER_V1` adapter
    must never import the mutable, still-evolving production
    `app.agent.investigation.causal_schemas`/`causal_grounding`/
    `evidence_identity` -- those contracts have since been tightened (an
    explicit `supports` reference is now required for a populated primary
    field; evidence-ID validation gained incident namespacing and stricter
    fail-closed rules) in ways that would silently change this frozen
    comparison's re-verified `grounding_valid` values if re-imported here
    (measured: 15 of 24 scored records would flip from `True` to `False`).
    `evaluations.causal_adapter_v1_contract` is a frozen, evaluation-owned
    byte-for-byte-behavioral port of the grounding code that actually ran at
    the time (`git show da75072:.../causal_grounding.py`), never updated to
    track future production changes. `ADAPTER_RULES_VERSION` and
    `adapter_rules_sha256()` are unaffected -- see
    `causal_adapter_v1_contract.historical_v1_contract_sha256()` for the
    separate, additional hash binding this historical grounding contract."""
    from evaluations.causal_adapter_v1_contract import HistoricalStructuredCausalHypothesisV1, validate_historical_v1_grounding

    if not record.structured_causal_hypothesis:
        return False
    try:
        hypothesis = HistoricalStructuredCausalHypothesisV1(**record.structured_causal_hypothesis)
    except Exception:
        return False
    errors = validate_historical_v1_grounding(hypothesis, available_evidence_ids=set(record.evidence_ids), incident_id=record.incident_id)
    return not errors
