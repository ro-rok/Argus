"""M8.5 Phase 3: builds the real `/alerts/ingest` payload from the M8.1
`AgentVisibleAlert` safe projection only -- never from the full
`ChaosScenario` (fault_type, injection_spec, ground_truth_causal_dimensions,
target_service, safety_allowlisted_services are never read here).

`app.api.routes.alerts.AlertIngestRequest` has exactly four fields
(`incident_id`, `service`, `alert_text`, `symptoms` -- see
backend/app/api/routes/alerts.py) and no `scenario_id`/`severity`/`fault`
field of any kind, so the contamination boundary is structural: there is no
field on the request this module could even accidentally put chaos ground
truth into. `assert_alert_payload_is_clean()` is still run as a
belt-and-suspenders check on top of that structural fact.
"""

from __future__ import annotations

import json

from chaos.schemas import AgentVisibleAlert

ALERT_INGEST_ALLOWED_KEYS = frozenset({"incident_id", "service", "alert_text", "symptoms"})

# Case-insensitive substrings that must never appear anywhere in a real
# ARGUS-bound alert payload -- chaos scenario IDs, fault mechanisms, and
# internal chaos/evaluation vocabulary. Deliberately does NOT forbid neutral
# operational words like "payment" -- naming which dependency is failing is
# realistic operational telemetry (see PHASE 3 of the M8.5 spec, whose own
# example alert says "checkout-service payment dependency calls failing");
# what must never leak is *how*/*why* it failed or that it was an
# artificially injected experiment.
FORBIDDEN_ALERT_SUBSTRINGS: tuple[str, ...] = (
    "chaos-001",
    "chaos-002",
    "chaos-003",
    "sigkill",
    "sigterm",
    "process_termination",
    "latency_injection",
    "resource_pressure",
    "injection_spec",
    "ground_truth_causal_dimensions",
    "chaos controller",
    "chaos scenario",
    "fault injection",
    "injected fault",
    "injected latency",
)

CHAOS_001_OPERATIONAL_SYMPTOMS: tuple[str, ...] = (
    "checkout-service 5xx/error rate increased",
    "checkout-service payment dependency calls failing",
    "customer checkout requests failing",
)


class DirtyAlertPayloadError(ValueError):
    """Raised when a constructed alert payload fails the contamination
    check -- either a disallowed key or a forbidden ground-truth substring."""


def assert_alert_payload_is_clean(payload: dict) -> None:
    extra_keys = set(payload) - ALERT_INGEST_ALLOWED_KEYS
    if extra_keys:
        raise DirtyAlertPayloadError(f"alert payload has disallowed keys: {sorted(extra_keys)}")
    serialized = json.dumps(payload, sort_keys=True).lower()
    hits = [needle for needle in FORBIDDEN_ALERT_SUBSTRINGS if needle in serialized]
    if hits:
        raise DirtyAlertPayloadError(f"alert payload leaks chaos ground truth/internal vocabulary: {hits}")


def build_chaos_001_alert_ingest_payload(agent_visible_alert: AgentVisibleAlert, *, incident_id: str) -> dict:
    """Builds the REAL-INC-001 alert payload for chaos-001 specifically --
    operational prose only, composed from `agent_visible_alert.
    human_alert_description` (itself already scrubbed of fault mechanism by
    the frozen M8.1 `to_agent_visible_alert()` projection) plus static,
    hand-authored operational symptom text, exactly like a scenario
    author writes `human_alert_description` in the frozen YAML itself."""
    payload = {
        "incident_id": incident_id,
        "service": agent_visible_alert.alerting_service,
        "alert_text": (
            "PagerDuty P1: Checkout error rate exceeded 20% over the recent window; "
            f"payment dependency failures observed. {agent_visible_alert.human_alert_description}"
        ),
        "symptoms": list(CHAOS_001_OPERATIONAL_SYMPTOMS),
    }
    assert_alert_payload_is_clean(payload)
    return payload


# M9.6: additive alert builders for REAL-INC-004 (chaos-002) / REAL-INC-005
# (chaos-003) -- same pattern as build_chaos_001_alert_ingest_payload above
# (operational prose + agent_visible_alert.human_alert_description + a
# static symptoms tuple, never the full ChaosScenario), never touching that
# function or CHAOS_001_OPERATIONAL_SYMPTOMS.

CHAOS_002_OPERATIONAL_SYMPTOMS: tuple[str, ...] = (
    "checkout-service latency increased on customer checkout requests",
    "checkout-service reporting elevated error rate on POST /checkout",
    "customer checkout requests timing out",
)

CHAOS_003_OPERATIONAL_SYMPTOMS: tuple[str, ...] = (
    "product-catalog-service latency increased on GET /products",
    "elevated response times for product browsing traffic",
)


def build_chaos_002_alert_ingest_payload(agent_visible_alert: AgentVisibleAlert, *, incident_id: str) -> dict:
    """Builds the REAL-INC-004 alert payload for chaos-002 -- operational
    prose only, mirrors build_chaos_001_alert_ingest_payload's pattern."""
    payload = {
        "incident_id": incident_id,
        "service": agent_visible_alert.alerting_service,
        "alert_text": (
            "PagerDuty P2: checkout-service latency and error rate elevated over the recent window; "
            f"payment dependency degradation suspected. {agent_visible_alert.human_alert_description}"
        ),
        "symptoms": list(CHAOS_002_OPERATIONAL_SYMPTOMS),
    }
    assert_alert_payload_is_clean(payload)
    return payload


def build_chaos_003_alert_ingest_payload(agent_visible_alert: AgentVisibleAlert, *, incident_id: str) -> dict:
    """Builds the REAL-INC-005 alert payload for chaos-003 -- operational
    prose only, mirrors build_chaos_001_alert_ingest_payload's pattern."""
    payload = {
        "incident_id": incident_id,
        "service": agent_visible_alert.alerting_service,
        "alert_text": (
            "PagerDuty P2: product-catalog-service latency elevated over the recent window. "
            f"{agent_visible_alert.human_alert_description}"
        ),
        "symptoms": list(CHAOS_003_OPERATIONAL_SYMPTOMS),
    }
    assert_alert_payload_is_clean(payload)
    return payload
