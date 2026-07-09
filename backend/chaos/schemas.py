"""ARGUS M8.1: frozen, versioned, offline scenario contract for real chaos
experiments (see docs/design-doc.md Section 6 Phase B, ROADMAP.md M8).

This module has no dependency on backend/app/* or backend/evaluations/* --
`chaos` is a standalone leaf package, exactly like evaluations/manifest.py
documents for itself ("no dependency on app.*"). The small
error_rate/latency/utilization/error_count metric-semantic vocabulary and
its compatible-unit table are intentionally DUPLICATED from
app/domain/metrics.py rather than imported, so the production-isolation
boundary (backend/tests/test_chaos_isolation.py) stays trivially provable:
there is no import edge from `chaos` to `app` at all, not just an absent
edge in the forbidden direction.

Only the chaos controller and a future chaos evaluator may read a full
`ChaosScenario` (fault_type, injection_spec, ground_truth_causal_dimensions,
recovery_spec, safety_allowlisted_services). Anything agent-facing must go
through `to_agent_visible_alert()`, which projects a scenario down to only
what a real alert payload would plausibly contain. See README.md, "Who sees
what", for the full contamination-boundary rationale.
"""

import re
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StringConstraints, model_validator

ARGUS_CHAOS_SCENARIO_V1 = "ARGUS_CHAOS_SCENARIO_V1"

NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

# Closed vocabulary matching the real service names in data/synthetic/incidents.json.
ServiceSlug = Literal[
    "cart-service",
    "checkout-service",
    "payment-service",
    "product-catalog-service",
    "shipping-service",
    "support-assistant-service",
]

FaultType = Literal["process_termination", "latency_injection", "resource_pressure"]

# Mirrors app.domain.metrics's MetricSemantic vocabulary -- duplicated, not
# imported (see module docstring).
MetricSemantic = Literal["error_rate", "latency", "utilization", "error_count"]
ThresholdUnit = Literal["percent", "milliseconds", "count"]
ComparisonOperator = Literal["greater_than", "greater_than_or_equal", "less_than", "less_than_or_equal"]

# Mirrors app.domain.metrics.CANONICAL_UNIT_BY_SEMANTIC -- duplicated, not
# imported (see module docstring).
_COMPATIBLE_UNIT_BY_SEMANTIC: dict[str, str] = {
    "error_rate": "percent",
    "latency": "milliseconds",
    "utilization": "percent",
    "error_count": "count",
}

_SCENARIO_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:[_-][a-z0-9]+)*$")


class StrictChaosModel(BaseModel):
    """Shared base: rejects any undeclared field, at every nesting level --
    mirrors evaluations.metric_schemas.StrictEvaluationModel."""

    model_config = ConfigDict(extra="forbid")


def _assert_semantic_unit_compatible(semantic: str, unit: str, *, field_label: str) -> None:
    expected_unit = _COMPATIBLE_UNIT_BY_SEMANTIC.get(semantic)
    if expected_unit is None or unit != expected_unit:
        raise ValueError(f"{field_label}: unit {unit!r} is not valid for metric_semantic {semantic!r}")


# ---------------------------------------------------------------------------
# Fault-type-tagged injection specs (discriminated union)
# ---------------------------------------------------------------------------


class ProcessTerminationSpec(StrictChaosModel):
    fault_type: Literal["process_termination"] = "process_termination"
    target_container_name: NonEmptyText
    termination_signal: Literal["SIGKILL", "SIGTERM"] = "SIGKILL"
    duration_seconds: PositiveInt


class LatencyInjectionSpec(StrictChaosModel):
    fault_type: Literal["latency_injection"] = "latency_injection"
    target_operation: NonEmptyText
    injected_latency_ms: PositiveInt
    duration_seconds: PositiveInt


class ResourcePressureSpec(StrictChaosModel):
    fault_type: Literal["resource_pressure"] = "resource_pressure"
    resource_type: Literal["cpu", "memory"]
    pressure_target_percent: float
    safety_cap_percent: float
    duration_seconds: PositiveInt

    @model_validator(mode="after")
    def _bounded_and_safety_capped(self) -> "ResourcePressureSpec":
        if not (0.0 < self.pressure_target_percent <= self.safety_cap_percent <= 100.0):
            raise ValueError(
                "resource pressure must satisfy 0 < pressure_target_percent <= "
                f"safety_cap_percent <= 100 (got {self.pressure_target_percent}, {self.safety_cap_percent})"
            )
        return self


InjectionSpec = Annotated[
    Union[ProcessTerminationSpec, LatencyInjectionSpec, ResourcePressureSpec],
    Field(discriminator="fault_type"),
]


# ---------------------------------------------------------------------------
# Ground truth (chaos-authored, always fully populated -- not evidence-gated
# the way the production agent's own StructuredCausalHypothesis is)
# ---------------------------------------------------------------------------


class ChaosGroundTruthCausalDimensions(StrictChaosModel):
    affected_component: NonEmptyText
    failure_mechanism: NonEmptyText
    triggering_change_or_condition: NonEmptyText
    dependency_or_resource: NonEmptyText
    causal_consequence: NonEmptyText


# ---------------------------------------------------------------------------
# Expected observable signal / recovery spec
# ---------------------------------------------------------------------------


class ExpectedObservableSignal(StrictChaosModel):
    observed_on_service: ServiceSlug
    metric_semantic: MetricSemantic
    comparison: ComparisonOperator
    threshold_value: float
    threshold_unit: ThresholdUnit
    # PagerDuty-style prose. This is the ONLY field on this model that ever
    # reaches the agent-visible projection (see to_agent_visible_alert) --
    # it must never itself name the fault mechanism (SIGKILL, latency
    # injection, resource pressure, etc).
    human_alert_description: NonEmptyText

    @model_validator(mode="after")
    def _unit_matches_semantic(self) -> "ExpectedObservableSignal":
        _assert_semantic_unit_compatible(self.metric_semantic, self.threshold_unit, field_label="expected_observable_signal")
        return self


class SupplementalLoadProfile(StrictChaosModel):
    """M9.6: an optional, additive, bounded EXTRA concurrent HTTP load
    profile the chaos controller may run for the duration of a scenario's
    fault window, on top of the M8.2 compose stack's own continuous
    ~1req/s load-generator container (never managed by the controller --
    see chaos.controller.runner's START_LOAD phase). See
    chaos.controller.load_amplifier's module docstring for why this exists
    (chaos-003's bounded CPU pressure needs dense concurrent requests, not
    just heavier CPU load, to produce an observable queueing-delay effect).
    Absent (None) for every scenario that does not declare it -- chaos-001/
    002 are completely unaffected by this addition. Concurrency is bounded
    again, independently, by chaos.controller.load_amplifier's own hardcoded
    ABSOLUTE_MAX_CONCURRENCY ceiling -- this schema-level bound is a first,
    not the only, line of defense."""

    target_path: NonEmptyText
    concurrency: PositiveInt
    request_timeout_seconds: float = 2.0

    @model_validator(mode="after")
    def _bounded(self) -> "SupplementalLoadProfile":
        if self.concurrency > 40:
            raise ValueError(f"supplemental_load_profile.concurrency must be <= 40, got {self.concurrency}")
        if not (0.0 < self.request_timeout_seconds <= 30.0):
            raise ValueError(
                f"supplemental_load_profile.request_timeout_seconds must be in (0, 30], got {self.request_timeout_seconds}"
            )
        return self


class ChaosRecoverySpec(StrictChaosModel):
    recovery_metric_semantic: MetricSemantic
    comparison: ComparisonOperator
    recovery_threshold_value: float
    recovery_threshold_unit: ThresholdUnit
    sustained_seconds: PositiveInt
    description: NonEmptyText

    @model_validator(mode="after")
    def _unit_matches_semantic(self) -> "ChaosRecoverySpec":
        _assert_semantic_unit_compatible(self.recovery_metric_semantic, self.recovery_threshold_unit, field_label="recovery_spec")
        return self


# ---------------------------------------------------------------------------
# Top-level scenario contract
# ---------------------------------------------------------------------------


class ChaosScenario(StrictChaosModel):
    scenario_id: str
    contract_version: Literal[ARGUS_CHAOS_SCENARIO_V1]
    title: NonEmptyText
    target_service: ServiceSlug
    observed_alert_service: ServiceSlug
    fault_type: FaultType
    injection_spec: InjectionSpec
    ground_truth_causal_dimensions: ChaosGroundTruthCausalDimensions
    expected_observable_signals: list[ExpectedObservableSignal] = Field(min_length=1)
    recovery_spec: ChaosRecoverySpec
    max_duration_seconds: PositiveInt
    safety_allowlisted_services: list[ServiceSlug] = Field(min_length=1)
    description: str | None = None
    # M9.6: additive, optional. See SupplementalLoadProfile docstring.
    supplemental_load_profile: SupplementalLoadProfile | None = None

    @model_validator(mode="after")
    def _scenario_id_is_machine_safe(self) -> "ChaosScenario":
        if not _SCENARIO_ID_PATTERN.fullmatch(self.scenario_id):
            raise ValueError(f"scenario_id not machine-safe: {self.scenario_id!r}")
        return self

    @model_validator(mode="after")
    def _fault_type_matches_injection_spec(self) -> "ChaosScenario":
        if self.fault_type != self.injection_spec.fault_type:
            raise ValueError(
                f"fault_type ({self.fault_type!r}) does not match injection_spec.fault_type "
                f"({self.injection_spec.fault_type!r})"
            )
        return self

    @model_validator(mode="after")
    def _injection_duration_bounded_by_max_duration(self) -> "ChaosScenario":
        if self.injection_spec.duration_seconds > self.max_duration_seconds:
            raise ValueError(
                f"injection_spec.duration_seconds ({self.injection_spec.duration_seconds}) exceeds "
                f"max_duration_seconds ({self.max_duration_seconds})"
            )
        return self

    @model_validator(mode="after")
    def _target_service_is_safety_allowlisted(self) -> "ChaosScenario":
        if self.target_service not in self.safety_allowlisted_services:
            raise ValueError(
                f"target_service ({self.target_service!r}) must appear in safety_allowlisted_services "
                f"({self.safety_allowlisted_services!r})"
            )
        return self


# ---------------------------------------------------------------------------
# Agent-visible projection (see README.md, "Who sees what")
# ---------------------------------------------------------------------------


class AgentVisibleAlert(StrictChaosModel):
    """Everything the production ARGUS agent is allowed to see about a chaos
    experiment: which service alerted, and a human alert description. Never
    fault_type, injection_spec, ground_truth_causal_dimensions,
    recovery_spec, safety_allowlisted_services, or target_service (when it
    differs from observed_alert_service)."""

    scenario_id: str
    alerting_service: ServiceSlug
    human_alert_description: NonEmptyText


def to_agent_visible_alert(scenario: ChaosScenario) -> AgentVisibleAlert:
    """Strips a ChaosScenario down to only what a real alert-ingest payload
    would plausibly contain. This is the only sanctioned way anything
    agent-facing may derive data from a ChaosScenario -- never call
    model_dump() on the full ChaosScenario and hand it to anything on the
    agent-visible side."""
    return AgentVisibleAlert(
        scenario_id=scenario.scenario_id,
        alerting_service=scenario.observed_alert_service,
        human_alert_description="; ".join(
            signal.human_alert_description for signal in scenario.expected_observable_signals
        ),
    )
