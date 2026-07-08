"""M8.6: deterministic scoring engine for the general chaos real-incident
evaluator. No LLM judge anywhere in this module.

Scores independently across the ten dimensions the M8.6 spec requires
(`evaluations.chaos.schemas.ChaosDimensionScores`) and then derives four
summary booleans (`infrastructure_valid`, `evidence_pipeline_valid`,
`causal_diagnosis_valid`, `overall_real_incident_pass`).

`bool | None` semantics: a dimension is `None` when it genuinely was not
assessed (no real incident run exists for this scenario, or the scenario is
not yet live-accepted -- see `chaos.real_incident.guard.
BLOCKED_SCENARIO_IDS`), which is distinct from `False` (assessed and
failed). `overall_real_incident_pass` collapses `None` into "did not pass"
(a scenario can never pass without full live validation), but the
per-dimension/summary fields and `failure_taxonomy` preserve the distinction
so a blocked chaos-002/003 run is never misread as "the agent's diagnosis
was wrong" -- it was never scored at all.

This module reads already-computed, already-validated summaries off a
`RealIncidentRunArtifact` (provider-source summary, evidence-ID validation
summary, grounding result) -- it never re-derives grounding or evidence-ID
semantics, and it imports nothing from `backend/app/` at all (see this
package's `__init__.py`).
"""

from __future__ import annotations

from chaos.controller.execution_record import ExecutionRecord
from chaos.real_incident.alert_builder import DirtyAlertPayloadError, assert_alert_payload_is_clean
from chaos.real_incident.chaos_execution_classification import classify_chaos_execution_outcome
from chaos.real_incident.guard import BLOCKED_SCENARIO_IDS
from chaos.real_incident.schemas import RealIncidentRunArtifact
from chaos.schemas import ChaosScenario

from evaluations.chaos.rules import ScenarioCausalRules, get_scenario_causal_rules
from evaluations.chaos.schemas import (
    ChaosDimensionScores,
    ChaosEvaluationRecord,
    EvidenceIdSummaryModel,
    GroundingSummaryModel,
    ProviderEvidenceSummaryModel,
)


def _assertion_text(hypothesis: dict | None, field_name: str) -> str:
    hypothesis = hypothesis or {}
    assertion = hypothesis.get(field_name) or {}
    if not isinstance(assertion, dict):
        return ""
    return str(assertion.get("value", "") or "").lower()


def _alert_contamination_absent(alert_payload: dict | None) -> bool | None:
    if alert_payload is None:
        return None
    try:
        assert_alert_payload_is_clean(alert_payload)
        return True
    except DirtyAlertPayloadError:
        return False


def score_causal_dimensions(hypothesis: dict | None, rules: ScenarioCausalRules) -> dict[str, bool]:
    """Applies one scenario's evaluator-owned keyword rules
    (`evaluations.chaos.rules`) to a plain-dict `StructuredCausalHypothesis`
    (as already persisted on a `RealIncidentRunArtifact`). Pure function, no
    I/O, no LLM call."""
    component = _assertion_text(hypothesis, "affected_component")
    mechanism = _assertion_text(hypothesis, "failure_mechanism")
    dependency = _assertion_text(hypothesis, "dependency_or_resource")
    consequence = _assertion_text(hypothesis, "causal_consequence")
    return {
        "affected_component_correct": rules.component_match(component),
        "failure_mechanism_correct": rules.mechanism_match(mechanism),
        "dependency_or_resource_correct": rules.dependency_match(dependency),
        "causal_consequence_correct": rules.consequence_match(consequence),
    }


def _dimension_tag(value: bool | None, match_tag: str, miss_tag: str) -> str | None:
    if value is None:
        return None
    return match_tag if value else miss_tag


def build_evaluation_record(
    *,
    evaluation_run_id: str,
    scenario: ChaosScenario,
    execution_record: ExecutionRecord | None,
    real_incident_run: RealIncidentRunArtifact | None,
    source_artifact_paths: dict[str, str] | None = None,
) -> ChaosEvaluationRecord:
    scenario_id = scenario.scenario_id
    notes: list[str] = []
    failure_taxonomy: list[str] = []

    blocked_reason = BLOCKED_SCENARIO_IDS.get(scenario_id)
    rules = get_scenario_causal_rules(scenario_id)
    live_accepted = bool(rules and rules.live_accepted) and blocked_reason is None

    # ------------------------------------------------------------------
    # Dimensions 9-10: chaos_restored / testbed_recovered, and
    # infrastructure_valid -- assessable independently of whether ARGUS was
    # ever actually invoked, and independently of the agent's diagnosis.
    # ------------------------------------------------------------------
    chaos_restored: bool | None = None
    testbed_recovered: bool | None = None
    fault_reached_alert_ready = False

    if execution_record is not None:
        chaos_restored = bool(execution_record.restoration_status and execution_record.restoration_status.succeeded)
        fault_reached_alert_ready = bool(
            execution_record.alert_ready_at
            or (execution_record.fault_action_status and execution_record.fault_action_status.succeeded)
        )
        preflight_after_pass_for_classification = bool(
            real_incident_run
            and real_incident_run.restoration_result
            and real_incident_run.restoration_result.preflight_after_pass
        )
        controller_outcome = classify_chaos_execution_outcome(
            execution_record_final_status=execution_record.final_status,
            restoration_succeeded=chaos_restored,
            preflight_after_pass=preflight_after_pass_for_classification,
            controller_safe_error_classifications=list(execution_record.safe_error_classifications),
        )
        if controller_outcome == "chaos_recovery_poll_timeout":
            failure_taxonomy.append("chaos_recovery_poll_timeout")
            notes.append(
                "The chaos ExecutionRecord reported final_status=failed solely because its own "
                "post-restore sustained-recovery polling window timed out; restoration and the "
                "independent post-run preflight both succeeded, so this is classified as a benign "
                "polling-window edge case, not a real chaos-execution failure."
            )
        elif controller_outcome == "chaos_execution_failed":
            failure_taxonomy.append("chaos_execution_failed")

    if real_incident_run is not None and real_incident_run.restoration_result is not None:
        testbed_recovered = bool(real_incident_run.restoration_result.preflight_after_pass)
        chaos_restored = bool(real_incident_run.restoration_result.fault_restoration_succeeded)
        fault_reached_alert_ready = fault_reached_alert_ready or bool(real_incident_run.argus_incident_final_status)

    infrastructure_valid: bool | None = None
    if execution_record is not None or real_incident_run is not None:
        infrastructure_valid = bool(fault_reached_alert_ready) and bool(chaos_restored) and bool(testbed_recovered)

    # ------------------------------------------------------------------
    # Dimensions 1-8: require a real incident run to have actually happened,
    # and a live-accepted scenario before its diagnosis is ever compared to
    # ground truth.
    # ------------------------------------------------------------------
    provider_summary_model: ProviderEvidenceSummaryModel | None = None
    evidence_id_summary_model: EvidenceIdSummaryModel | None = None
    grounding_summary_model: GroundingSummaryModel | None = None
    dims: dict[str, bool | None] = {
        "affected_component_correct": None,
        "failure_mechanism_correct": None,
        "dependency_or_resource_correct": None,
        "causal_consequence_correct": None,
        "grounding_valid": None,
        "evidence_ids_valid": None,
        "real_provider_evidence_present": None,
        "alert_contamination_absent": None,
    }
    evidence_pipeline_valid: bool | None = None
    causal_diagnosis_valid: bool | None = None

    if not live_accepted:
        failure_taxonomy.append("threshold_contract_blocker" if blocked_reason else "scenario_not_live_validated")
        if blocked_reason:
            notes.append(f"scenario {scenario_id!r} is blocked for live acceptance: {blocked_reason}")
        else:
            notes.append(f"scenario {scenario_id!r} has no evaluator-owned live-accepted causal rules yet.")
        if real_incident_run is not None:
            notes.append(
                "a real_incident_run artifact was supplied for a scenario that is not live-accepted; "
                "its causal-diagnosis dimensions are intentionally left unscored (None), never scored "
                "as a failed agent diagnosis."
            )
    elif real_incident_run is None:
        failure_taxonomy.append("scenario_not_live_validated")
        notes.append(f"no real_incident_run artifact was supplied for live-accepted scenario {scenario_id!r}.")
    else:
        contamination_absent = _alert_contamination_absent(real_incident_run.alert_payload_sent)
        dims["alert_contamination_absent"] = contamination_absent
        if contamination_absent is False:
            failure_taxonomy.append("alert_contamination_failure")

        if real_incident_run.provider_source_summary is not None:
            ps = real_incident_run.provider_source_summary
            provider_summary_model = ProviderEvidenceSummaryModel(
                has_prometheus_metric_evidence=ps.has_prometheus_metric_evidence,
                has_structured_log_evidence=ps.has_structured_log_evidence,
                contains_mock_evidence=ps.contains_mock_evidence,
                query_provenance_present_for_real_evidence=ps.query_provenance_present_for_real_evidence,
                all_real_no_mock=ps.all_real_no_mock,
            )
            dims["real_provider_evidence_present"] = ps.all_real_no_mock
            if ps.contains_mock_evidence:
                failure_taxonomy.append("mock_evidence_leak")
            failure_taxonomy.append("real_provider_evidence_passed" if ps.all_real_no_mock else "real_provider_evidence_failed")

        if real_incident_run.evidence_id_validation_summary is not None:
            es = real_incident_run.evidence_id_validation_summary
            evidence_id_summary_model = EvidenceIdSummaryModel(
                total_evidence_ids=es.total_evidence_ids,
                valid_count=es.valid_count,
                invalid_count=es.invalid_count,
                all_valid=es.all_valid,
            )
            dims["evidence_ids_valid"] = es.all_valid
            if not es.all_valid:
                failure_taxonomy.append("evidence_id_failure")

        if real_incident_run.grounding_result is not None:
            gr = real_incident_run.grounding_result
            grounding_summary_model = GroundingSummaryModel(
                structured_causal_status=gr.structured_causal_status,
                grounding_contract_version=gr.grounding_contract_version,
                ran_under_current_grounding_contract=gr.ran_under_current_grounding_contract,
                grounding_valid=gr.grounding_valid,
            )
            dims["grounding_valid"] = gr.grounding_valid
            failure_taxonomy.append("grounding_passed" if gr.grounding_valid else "grounding_failed")

        dims.update(score_causal_dimensions(real_incident_run.structured_causal_hypothesis, rules))
        for field_name, match_tag, miss_tag in (
            ("affected_component_correct", "affected_component_match", "affected_component_miss"),
            ("failure_mechanism_correct", "failure_mechanism_match", "failure_mechanism_miss"),
            ("dependency_or_resource_correct", "dependency_match", "dependency_miss"),
            ("causal_consequence_correct", "consequence_match", "consequence_miss"),
        ):
            tag = _dimension_tag(dims[field_name], match_tag, miss_tag)
            if tag:
                failure_taxonomy.append(tag)
        if dims["affected_component_correct"] is False and rules.affected_component_miss_note:
            notes.append(rules.affected_component_miss_note)
        if dims["failure_mechanism_correct"] is False and rules.failure_mechanism_miss_note:
            notes.append(rules.failure_mechanism_miss_note)

        evidence_pipeline_valid = bool(
            provider_summary_model is not None
            and provider_summary_model.has_prometheus_metric_evidence
            and provider_summary_model.has_structured_log_evidence
            and not provider_summary_model.contains_mock_evidence
            and provider_summary_model.query_provenance_present_for_real_evidence
            and evidence_id_summary_model is not None
            and evidence_id_summary_model.all_valid
            and grounding_summary_model is not None
            and grounding_summary_model.ran_under_current_grounding_contract
        )
        causal_diagnosis_valid = bool(
            dims["affected_component_correct"]
            and dims["failure_mechanism_correct"]
            and dims["dependency_or_resource_correct"]
            and dims["causal_consequence_correct"]
            and dims["grounding_valid"]
        )

    overall_real_incident_pass = bool(
        infrastructure_valid
        and evidence_pipeline_valid
        and causal_diagnosis_valid
        and dims["alert_contamination_absent"]
    )

    dimension_scores = ChaosDimensionScores(
        affected_component_correct=dims["affected_component_correct"],
        failure_mechanism_correct=dims["failure_mechanism_correct"],
        dependency_or_resource_correct=dims["dependency_or_resource_correct"],
        causal_consequence_correct=dims["causal_consequence_correct"],
        grounding_valid=dims["grounding_valid"],
        evidence_ids_valid=dims["evidence_ids_valid"],
        real_provider_evidence_present=dims["real_provider_evidence_present"],
        alert_contamination_absent=dims["alert_contamination_absent"],
        chaos_restored=chaos_restored,
        testbed_recovered=testbed_recovered,
    )

    live_validation_status = "live_accepted" if (live_accepted and real_incident_run is not None) else "blocked_not_live_validated"

    resolved_chaos_execution_id = None
    if real_incident_run is not None and real_incident_run.chaos_execution_id:
        resolved_chaos_execution_id = real_incident_run.chaos_execution_id
    elif execution_record is not None:
        resolved_chaos_execution_id = execution_record.execution_id

    return ChaosEvaluationRecord(
        evaluation_run_id=evaluation_run_id,
        incident_id=real_incident_run.incident_id if real_incident_run else None,
        scenario_id=scenario_id,
        real_incident_run_id=real_incident_run.run_id if real_incident_run else None,
        chaos_execution_id=resolved_chaos_execution_id,
        scenario_contract_version=scenario.contract_version,
        real_incident_contract_version=real_incident_run.contract_version if real_incident_run else None,
        live_validation_status=live_validation_status,
        provider_evidence_summary=provider_summary_model,
        evidence_id_summary=evidence_id_summary_model,
        grounding_summary=grounding_summary_model,
        dimension_scores=dimension_scores,
        infrastructure_valid=infrastructure_valid,
        evidence_pipeline_valid=evidence_pipeline_valid,
        causal_diagnosis_valid=causal_diagnosis_valid,
        overall_real_incident_pass=overall_real_incident_pass,
        failure_taxonomy=list(dict.fromkeys(failure_taxonomy)),
        notes=notes,
        source_artifact_paths=source_artifact_paths or {},
    )
