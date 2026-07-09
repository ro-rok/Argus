"""M9.3: read-only scoring adapter for model-validation diagnostic outputs.

No LLM judge. Suite A (REAL-INC-001/002/003, all scenario_id=chaos-001;
M9.6 additionally REAL-INC-004=chaos-002/REAL-INC-005=chaos-003) reuses the
existing, unmodified `evaluations.chaos.scorer_v3.score_causal_dimensions_v3`
+ `evaluations.chaos.rules.get_scenario_causal_rules` -- the same accepted
V3 keyword-rule scorer M8 already uses, never a new or loosened rule set.

Suite B (frozen golden incidents) has no deterministic root-cause/mechanism
scorer this module reuses (the frozen M7 baseline's own keyword-normalization
scorer is production evaluator code out of M9's read-only-reuse scope to
integrate safely within this milestone) -- Suite B is scored on structural
compliance dimensions only (schema validity, evidence-reference validity,
confidence range), honestly labeled as such rather than inventing a new
correctness rule.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from evaluations.chaos.rules import get_scenario_causal_rules
from evaluations.chaos.scorer_v3 import score_causal_dimensions_v3
from evaluations.model_validation.diagnosis_schema import ModelDiagnosisOutput
from evaluations.model_validation.input_schema import ModelValidationInput

SUITE_A_SCENARIO_ID = "chaos-001"

# M9.6: Suite A now spans three distinct real chaos scenarios, not just
# chaos-001 -- this maps each real incident to the scenario whose
# evaluations.chaos.rules keyword rules actually apply to it. Additive only;
# REAL-INC-001/002/003 keep resolving to chaos-001 exactly as before.
SUITE_A_SCENARIO_ID_BY_INCIDENT: dict[str, str] = {
    "REAL-INC-001": "chaos-001",
    "REAL-INC-002": "chaos-001",
    "REAL-INC-003": "chaos-001",
    "REAL-INC-004": "chaos-002",
    "REAL-INC-005": "chaos-003",
}


def _resolve_suite_a_scenario_id(source_incident_id: str) -> str:
    return SUITE_A_SCENARIO_ID_BY_INCIDENT.get(source_incident_id, SUITE_A_SCENARIO_ID)


class StructuralComplianceScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_valid: bool
    evidence_reference_valid: bool
    invalid_evidence_ids: list[str] = []
    confidence_in_range: bool
    field_completeness: float


class DiagnosticScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str
    scored_with: str
    structural: StructuralComplianceScore
    dimension_scores: dict | None = None
    all_dimensions_correct: bool | None = None


def _to_v3_dict(diagnosis: ModelDiagnosisOutput) -> dict:
    def wrap(value: str | None) -> dict | None:
        return {"value": value} if value else None

    return {
        "symptom_component": wrap(diagnosis.symptom_component),
        "root_cause_component": wrap(diagnosis.root_cause_component),
        "failure_mechanism": wrap(diagnosis.failure_mechanism),
        "dependency_or_resource": wrap(diagnosis.dependency_or_resource),
        "causal_consequence": wrap(diagnosis.causal_consequence),
    }


def score_structural_compliance(diagnosis: ModelDiagnosisOutput | None, model_input: ModelValidationInput) -> StructuralComplianceScore:
    if diagnosis is None:
        return StructuralComplianceScore(schema_valid=False, evidence_reference_valid=False, confidence_in_range=False, field_completeness=0.0)

    allowed = set(model_input.allowed_evidence_ids)
    invalid_ids = [eid for eid in diagnosis.evidence_ids_used if eid not in allowed]

    required_fields = [diagnosis.symptom_component, diagnosis.root_cause_component, diagnosis.failure_mechanism, diagnosis.causal_consequence, diagnosis.explanation]
    completeness = sum(1 for f in required_fields if f and f.strip()) / len(required_fields)

    return StructuralComplianceScore(
        schema_valid=True,
        evidence_reference_valid=not invalid_ids,
        invalid_evidence_ids=invalid_ids,
        confidence_in_range=0.0 <= diagnosis.confidence <= 1.0,
        field_completeness=completeness,
    )


def score_diagnosis(diagnosis: ModelDiagnosisOutput | None, model_input: ModelValidationInput) -> DiagnosticScore:
    structural = score_structural_compliance(diagnosis, model_input)

    if model_input.suite == "suite_a_real_incident" and diagnosis is not None:
        scenario_id = _resolve_suite_a_scenario_id(model_input.source_incident_id)
        rules = get_scenario_causal_rules(scenario_id)
        if rules is not None:
            dims = score_causal_dimensions_v3(_to_v3_dict(diagnosis), rules)
            return DiagnosticScore(
                case_id=model_input.case_id,
                scored_with=f"evaluations.chaos.scorer_v3.score_causal_dimensions_v3 (unmodified, existing V3 rules, scenario_id={scenario_id!r})",
                structural=structural,
                dimension_scores=dims,
                all_dimensions_correct=all(dims.values()),
            )

    return DiagnosticScore(
        case_id=model_input.case_id,
        scored_with="structural_compliance_only (no deterministic golden-incident correctness scorer reused in M9)",
        structural=structural,
        dimension_scores=None,
        all_dimensions_correct=None,
    )
