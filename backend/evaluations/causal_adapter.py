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
    same deterministic, production-owned structural check
    (`causal_grounding.validate_causal_grounding()`) against
    `record.evidence_ids`, reconstructed from this record alone.

    M7.4 final contract consistency closure, Item 2: `validate_causal_grounding()`
    gained a mandatory `evidence_id_schema_version` parameter (no silent
    default) so every caller states explicitly which evidence-ID format it
    expects. This frozen `ARGUS_CAUSAL_ADAPTER_V1` adapter passes
    `EVIDENCE_ID_SCHEMA_V1` (V1-compatibility mode, which also accepts V2-
    format IDs) -- not a rules/behavior change, just the plumbing needed to
    keep validating this comparison run's own historical V1-format evidence
    IDs (`tool:<tool_name>:obs-<n>`) exactly as before. `ADAPTER_RULES_VERSION`
    and `adapter_rules_sha256()` are untouched by this parameter."""
    from app.agent.investigation.causal_grounding import validate_causal_grounding
    from app.agent.investigation.causal_schemas import StructuredCausalHypothesis
    from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V1

    if not record.structured_causal_hypothesis:
        return False
    try:
        hypothesis = StructuredCausalHypothesis(**record.structured_causal_hypothesis)
    except Exception:
        return False
    errors = validate_causal_grounding(
        hypothesis, available_evidence_ids=set(record.evidence_ids), incident_id=record.incident_id,
        evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V1,
    )
    return not errors
