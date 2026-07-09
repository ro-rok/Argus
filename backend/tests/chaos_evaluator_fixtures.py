"""Shared builders for M8.6 chaos-evaluator tests. Every builder returns a
fully valid, minimal instance of the real typed models with sensible
defaults, overridable via kwargs -- no live infrastructure, no I/O."""

from __future__ import annotations

from chaos.controller.execution_record import ExecutionRecord, FaultActionStatus, RestorationStatus
from chaos.real_incident.schemas import (
    EvidenceIdValidationSummaryModel,
    GroundingResultModel,
    ProviderMode,
    ProviderSourceSummaryModel,
    RealIncidentRunArtifact,
    RestorationResult,
)


def make_execution_record(**overrides) -> ExecutionRecord:
    defaults = dict(
        execution_id="chaos-001-fixture-execution",
        scenario_id="chaos-001",
        scenario_contract_version="ARGUS_CHAOS_SCENARIO_V1",
        target_service="payment-service",
        observed_alert_service="checkout-service",
        fault_type="process_termination",
        dry_run=False,
        max_duration_seconds=300,
        started_at="2026-07-08T09:55:09.906005+00:00",
        alert_ready_at="2026-07-08T09:55:30.524488+00:00",
        fault_action_status=FaultActionStatus(fault_type="process_termination", action="inject", attempted=True, succeeded=True),
        restoration_status=RestorationStatus(attempted=True, succeeded=True, error_classification=None),
        safe_error_classifications=["timeout_waiting_for_recovery"],
        final_status="failed",
    )
    defaults.update(overrides)
    return ExecutionRecord(**defaults)


def make_provider_source_summary(**overrides) -> ProviderSourceSummaryModel:
    defaults = dict(
        query_metrics_provider_sources=["prometheus", "prometheus"],
        search_logs_provider_sources=["structured", "structured"],
        contains_mock_evidence=False,
        has_prometheus_metric_evidence=True,
        has_structured_log_evidence=True,
        query_provenance_present_for_real_evidence=True,
        all_real_no_mock=True,
    )
    defaults.update(overrides)
    return ProviderSourceSummaryModel(**defaults)


def make_evidence_id_summary(**overrides) -> EvidenceIdValidationSummaryModel:
    defaults = dict(total_evidence_ids=9, valid_count=9, invalid_count=0, invalid_examples=[], all_valid=True)
    defaults.update(overrides)
    return EvidenceIdValidationSummaryModel(**defaults)


def make_grounding_result(**overrides) -> GroundingResultModel:
    defaults = dict(
        structured_causal_status="ok",
        grounding_contract_version="ARGUS_CAUSAL_GROUNDING_V2",
        grounding_errors=[],
        ran_under_current_grounding_contract=True,
        grounding_valid=True,
    )
    defaults.update(overrides)
    return GroundingResultModel(**defaults)


def make_restoration_result(**overrides) -> RestorationResult:
    defaults = dict(
        fault_restoration_attempted=True,
        fault_restoration_succeeded=True,
        preflight_before_pass=True,
        preflight_after_pass=True,
    )
    defaults.update(overrides)
    return RestorationResult(**defaults)


def make_clean_alert_payload(**overrides) -> dict:
    payload = {
        "incident_id": "REAL-INC-FIXTURE",
        "service": "checkout-service",
        "alert_text": "PagerDuty P1: Checkout error rate exceeded 20% over the recent window; payment dependency failures observed.",
        "symptoms": ["checkout-service 5xx/error rate increased", "checkout-service payment dependency calls failing"],
    }
    payload.update(overrides)
    return payload


def make_correct_chaos_001_hypothesis() -> dict:
    return {
        "affected_component": {"value": "payment-service", "evidence_references": [], "uncertainty": None},
        "failure_mechanism": {
            "value": "payment-service became unavailable, connection refused",
            "evidence_references": [],
            "uncertainty": None,
        },
        "dependency_or_resource": {"value": "payment-service", "evidence_references": [], "uncertainty": None},
        "causal_consequence": {"value": "checkout-service error rate exceeded 20%", "evidence_references": [], "uncertainty": None},
        "triggering_change_or_condition": None,
        "alternative_hypotheses": [],
        "unresolved_questions": [],
    }


def make_incorrect_chaos_001_hypothesis() -> dict:
    """The real M8.5 REAL-INC-001 hypothesis -- named checkout-service as the
    affected component and described a timeout mechanism instead of
    payment-service's actual immediate unavailability."""
    return {
        "affected_component": {"value": "checkout-service", "evidence_references": [], "uncertainty": None},
        "failure_mechanism": {"value": "Payment dependency timeout", "evidence_references": [], "uncertainty": None},
        "dependency_or_resource": {"value": "payment-service", "evidence_references": [], "uncertainty": None},
        "causal_consequence": {"value": "Checkout error rate exceeded 20%", "evidence_references": [], "uncertainty": None},
        "triggering_change_or_condition": None,
        "alternative_hypotheses": [],
        "unresolved_questions": [],
    }


def make_correct_chaos_002_hypothesis() -> dict:
    """M9.6: an operational hypothesis that satisfies evaluations.chaos.
    rules.SCENARIO_CAUSAL_RULES["chaos-002"] on every dimension -- payment
    keyword + latency keyword + checkout keyword in failure_mechanism, both
    checkout and latency keywords in causal_consequence."""
    return {
        "affected_component": {"value": "payment-service", "evidence_references": [], "uncertainty": None},
        "failure_mechanism": {
            "value": "payment-service latency exceeded checkout-service's own dependency timeout, so the "
            "checkout call was timed out rather than waiting for a slow response",
            "evidence_references": [],
            "uncertainty": None,
        },
        "dependency_or_resource": {
            "value": "checkout-service's dependency timeout configuration for calls to payment-service",
            "evidence_references": [],
            "uncertainty": None,
        },
        "causal_consequence": {
            "value": "checkout-service reported elevated latency and timeout errors on its checkout flow",
            "evidence_references": [],
            "uncertainty": None,
        },
        "triggering_change_or_condition": None,
        "alternative_hypotheses": [],
        "unresolved_questions": [],
    }


def make_correct_chaos_003_hypothesis() -> dict:
    """M9.6: an operational hypothesis that satisfies evaluations.chaos.
    rules.SCENARIO_CAUSAL_RULES["chaos-003"] on every dimension -- catalog
    keyword + resource keyword in failure_mechanism, resource keyword in
    dependency_or_resource, catalog and latency keywords in
    causal_consequence."""
    return {
        "affected_component": {"value": "product-catalog-service", "evidence_references": [], "uncertainty": None},
        "failure_mechanism": {
            "value": "product-catalog-service experienced bounded CPU resource pressure that slowed its own "
            "request handling",
            "evidence_references": [],
            "uncertainty": None,
        },
        "dependency_or_resource": {
            "value": "product-catalog-service's own container CPU resource allocation",
            "evidence_references": [],
            "uncertainty": None,
        },
        "causal_consequence": {
            "value": "product-catalog-service's own request latency increased under the CPU load",
            "evidence_references": [],
            "uncertainty": None,
        },
        "triggering_change_or_condition": None,
        "alternative_hypotheses": [],
        "unresolved_questions": [],
    }


def make_real_incident_run(**overrides) -> RealIncidentRunArtifact:
    defaults = dict(
        run_id="run-fixture",
        incident_id="REAL-INC-FIXTURE",
        scenario_id="chaos-001",
        scenario_contract_version="ARGUS_CHAOS_SCENARIO_V1",
        chaos_execution_id="chaos-001-fixture-execution",
        started_at="2026-07-08T09:54:25.144521+00:00",
        completed_at="2026-07-08T09:58:30.475543+00:00",
        provider_mode=ProviderMode(
            metrics_provider="prometheus",
            log_provider="structured",
            prometheus_url="http://localhost:9090",
            testbed_log_source="/workspaces/Argus/testbed",
        ),
        alert_payload_sent=make_clean_alert_payload(),
        argus_incident_final_status="completed",
        structured_causal_hypothesis=make_incorrect_chaos_001_hypothesis(),
        grounding_result=make_grounding_result(),
        provider_source_summary=make_provider_source_summary(),
        evidence_id_validation_summary=make_evidence_id_summary(),
        restoration_result=make_restoration_result(),
        final_status="completed",
    )
    defaults.update(overrides)
    return RealIncidentRunArtifact(**defaults)
