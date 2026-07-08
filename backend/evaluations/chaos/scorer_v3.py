"""M8.9: additive V3-aware causal-contract scoring + V2/V3 comparison
record builder.

Never modifies `evaluations.chaos.scorer` (V2, frozen) -- this module calls
`build_evaluation_record()` (unmodified) to get the authoritative V2 result,
then independently scores the additive Causal Contract V3 hypothesis
(`structured_causal_hypothesis_v3`) using the SAME per-scenario ground-truth
keyword semantics `evaluations.chaos.rules` already defines for V2's
`component_match()`/`mechanism_match()`/`dependency_match()`/
`consequence_match()` -- root_cause_component reuses `component_match()`
unchanged (the V3 ground truth for "the failed component" is identical to
V2's `affected_component` ground truth; only the field NAME the LLM is asked
to fill changed). Only `symptom_component_correct` is a genuinely new
dimension, scored via the new `symptom_component_match()` keyword rule
(`rules.py`, additive).

No LLM judge. No new evidence-ID/grounding semantics: V3 grounding validity
is read from `structured_causal_status_v3` (already computed by
`hypothesis_generator_node`'s `validate_causal_grounding_v3()`, itself the
identical `ARGUS_CAUSAL_GROUNDING_V2` rule applied to V3's field set -- see
`causal_grounding.py`), never re-derived here.
"""

from __future__ import annotations

from chaos.controller.execution_record import ExecutionRecord
from chaos.real_incident.schemas import RealIncidentRunArtifact
from chaos.schemas import ChaosScenario

from evaluations.chaos.rules import ScenarioCausalRules, get_scenario_causal_rules
from evaluations.chaos.schemas import (
    CAUSAL_CONTRACT_V2,
    CAUSAL_CONTRACT_V3,
    ChaosCausalContractComparisonRecord,
    ChaosDimensionScoresV3,
)
from evaluations.chaos.scorer import build_evaluation_record

_V3_SUCCESS_STATUS = "ok"


def _assertion_text(hypothesis: dict | None, field_name: str) -> str:
    """Independent copy of `evaluations.chaos.scorer._assertion_text` --
    kept local so this module has no dependency on scorer.py's private
    helpers, and scorer.py stays completely untouched by this addition."""
    hypothesis = hypothesis or {}
    assertion = hypothesis.get(field_name) or {}
    if not isinstance(assertion, dict):
        return ""
    return str(assertion.get("value", "") or "").lower()


def score_causal_dimensions_v3(hypothesis_v3: dict | None, rules: ScenarioCausalRules) -> dict[str, bool]:
    """Applies one scenario's evaluator-owned keyword rules to a plain-dict
    Causal Contract V3 hypothesis. Pure function, no I/O, no LLM call.
    `root_cause_component` is scored via `rules.component_match()` --
    literally the same method/keywords V2 uses for `affected_component`,
    never a separate or looser rule."""
    symptom = _assertion_text(hypothesis_v3, "symptom_component")
    root_cause = _assertion_text(hypothesis_v3, "root_cause_component")
    mechanism = _assertion_text(hypothesis_v3, "failure_mechanism")
    dependency = _assertion_text(hypothesis_v3, "dependency_or_resource")
    consequence = _assertion_text(hypothesis_v3, "causal_consequence")
    return {
        "symptom_component_correct": rules.symptom_component_match(symptom),
        "root_cause_component_correct": rules.component_match(root_cause),
        "failure_mechanism_correct": rules.mechanism_match(mechanism),
        "dependency_or_resource_correct": rules.dependency_match(dependency),
        "causal_consequence_correct": rules.consequence_match(consequence),
    }


def _v3_dimension_tag(value: bool, match_tag: str, miss_tag: str) -> str:
    return match_tag if value else miss_tag


def build_causal_contract_comparison_record(
    *,
    evaluation_run_id: str,
    scenario: ChaosScenario,
    execution_record: ExecutionRecord | None,
    real_incident_run: RealIncidentRunArtifact | None,
    source_artifact_paths: dict[str, str] | None = None,
) -> ChaosCausalContractComparisonRecord:
    # V2 result via the frozen, unmodified evaluator -- the authoritative
    # source for every shared (hypothesis-version-agnostic) dimension too.
    v2_record = build_evaluation_record(
        evaluation_run_id=evaluation_run_id,
        scenario=scenario,
        execution_record=execution_record,
        real_incident_run=real_incident_run,
        source_artifact_paths=source_artifact_paths,
    )

    rules = get_scenario_causal_rules(scenario.scenario_id)
    notes: list[str] = list(v2_record.notes)
    failure_taxonomy_v3: list[str] = []

    hypothesis_v3 = real_incident_run.structured_causal_hypothesis_v3 if real_incident_run else None
    status_v3 = real_incident_run.structured_causal_status_v3 if real_incident_run else None

    symptom_component_observed: str | None = None
    root_cause_component_observed: str | None = None
    v3_available = False
    v3_dims = ChaosDimensionScoresV3()
    v3_grounding_valid: bool | None = None
    v3_causal_diagnosis_valid: bool | None = None

    is_live_accepted = v2_record.live_validation_status == "live_accepted"

    if is_live_accepted and hypothesis_v3 is not None:
        symptom_component_observed = _assertion_text(hypothesis_v3, "symptom_component") or None
        root_cause_component_observed = _assertion_text(hypothesis_v3, "root_cause_component") or None
        v3_grounding_valid = status_v3 == _V3_SUCCESS_STATUS

        if status_v3 == _V3_SUCCESS_STATUS and rules is not None:
            v3_available = True
            dims = score_causal_dimensions_v3(hypothesis_v3, rules)
            v3_dims = ChaosDimensionScoresV3(**dims)
            for field_name, match_tag, miss_tag in (
                ("symptom_component_correct", "symptom_component_match", "symptom_component_miss"),
                ("root_cause_component_correct", "root_cause_component_match", "root_cause_component_miss"),
                ("failure_mechanism_correct", "failure_mechanism_match", "failure_mechanism_miss"),
                ("dependency_or_resource_correct", "dependency_match", "dependency_miss"),
                ("causal_consequence_correct", "consequence_match", "consequence_miss"),
            ):
                failure_taxonomy_v3.append(_v3_dimension_tag(dims[field_name], match_tag, miss_tag))
            failure_taxonomy_v3.append("grounding_passed" if v3_grounding_valid else "grounding_failed")

            v3_causal_diagnosis_valid = bool(
                dims["symptom_component_correct"]
                and dims["root_cause_component_correct"]
                and dims["failure_mechanism_correct"]
                and dims["dependency_or_resource_correct"]
                and dims["causal_consequence_correct"]
                and v3_grounding_valid
            )
        else:
            failure_taxonomy_v3.append("grounding_failed")
            notes.append(f"V3 hypothesis present but structured_causal_status_v3={status_v3!r} (expected 'ok') -- V3 not scored as available.")
    elif not is_live_accepted:
        failure_taxonomy_v3.append("scenario_not_live_validated")

    # Phase A selection rule: prefer V3 when it is present and structurally
    # valid; otherwise fall back to V2, recording why.
    if hypothesis_v3 is not None and status_v3 == _V3_SUCCESS_STATUS:
        causal_contract_scored = CAUSAL_CONTRACT_V3
        component_scoring_field = "root_cause_component"
        scoring_fallback_reason = None
    else:
        causal_contract_scored = CAUSAL_CONTRACT_V2
        component_scoring_field = "affected_component"
        if hypothesis_v3 is None:
            scoring_fallback_reason = "structured_causal_hypothesis_v3 not present on this artifact"
        else:
            scoring_fallback_reason = f"structured_causal_status_v3={status_v3!r} (expected 'ok')"

    v3_overall_pass = bool(
        v2_record.infrastructure_valid
        and v2_record.evidence_pipeline_valid
        and v3_causal_diagnosis_valid
        and v2_record.dimension_scores.alert_contamination_absent
    )

    return ChaosCausalContractComparisonRecord(
        evaluation_run_id=evaluation_run_id,
        incident_id=v2_record.incident_id,
        scenario_id=scenario.scenario_id,
        real_incident_run_id=v2_record.real_incident_run_id,
        chaos_execution_id=v2_record.chaos_execution_id,
        infrastructure_valid=v2_record.infrastructure_valid,
        evidence_pipeline_valid=v2_record.evidence_pipeline_valid,
        alert_contamination_absent=v2_record.dimension_scores.alert_contamination_absent,
        provider_evidence_summary=v2_record.provider_evidence_summary,
        evidence_id_summary=v2_record.evidence_id_summary,
        v2_dimension_scores=v2_record.dimension_scores,
        v2_grounding_valid=v2_record.dimension_scores.grounding_valid,
        v2_causal_diagnosis_valid=v2_record.causal_diagnosis_valid,
        v2_overall_pass=v2_record.overall_real_incident_pass,
        v3_available=v3_available,
        v3_dimension_scores=v3_dims,
        v3_grounding_valid=v3_grounding_valid,
        v3_causal_diagnosis_valid=v3_causal_diagnosis_valid,
        v3_overall_pass=v3_overall_pass,
        causal_contract_scored=causal_contract_scored,
        component_scoring_field=component_scoring_field,
        symptom_component_observed=symptom_component_observed,
        root_cause_component_observed=root_cause_component_observed,
        scoring_fallback_reason=scoring_fallback_reason,
        failure_taxonomy_v3=list(dict.fromkeys(failure_taxonomy_v3)),
        notes=notes,
        source_artifact_paths=source_artifact_paths or {},
    )
