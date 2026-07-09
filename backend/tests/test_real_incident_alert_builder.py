"""M8.5 offline tests: the real alert payload sent to ARGUS must be built
only from the M8.1 safe projection and must never leak chaos ground truth
or internal chaos/injection vocabulary."""

import pytest

from chaos.real_incident.alert_builder import (
    ALERT_INGEST_ALLOWED_KEYS,
    DirtyAlertPayloadError,
    assert_alert_payload_is_clean,
    build_chaos_001_alert_ingest_payload,
    build_chaos_002_alert_ingest_payload,
    build_chaos_003_alert_ingest_payload,
)
from chaos.registry import load_all_scenarios
from chaos.schemas import to_agent_visible_alert

SCENARIOS = load_all_scenarios()


def test_build_chaos_001_alert_payload_has_only_allowed_keys():
    agent_visible_alert = to_agent_visible_alert(SCENARIOS["chaos-001"])
    payload = build_chaos_001_alert_ingest_payload(agent_visible_alert, incident_id="REAL-INC-001")
    assert set(payload) == ALERT_INGEST_ALLOWED_KEYS


def test_build_chaos_001_alert_payload_never_names_the_fault_mechanism():
    agent_visible_alert = to_agent_visible_alert(SCENARIOS["chaos-001"])
    payload = build_chaos_001_alert_ingest_payload(agent_visible_alert, incident_id="REAL-INC-001")
    serialized = str(payload).lower()
    for forbidden in ("chaos-001", "sigkill", "process_termination", "injection_spec", "ground_truth", "chaos controller"):
        assert forbidden not in serialized


def test_build_chaos_001_alert_payload_service_is_the_alerting_service_not_the_target():
    scenario = SCENARIOS["chaos-001"]
    agent_visible_alert = to_agent_visible_alert(scenario)
    payload = build_chaos_001_alert_ingest_payload(agent_visible_alert, incident_id="REAL-INC-001")
    assert payload["service"] == scenario.observed_alert_service == "checkout-service"


def test_build_chaos_001_alert_payload_uses_the_given_incident_id():
    agent_visible_alert = to_agent_visible_alert(SCENARIOS["chaos-001"])
    payload = build_chaos_001_alert_ingest_payload(agent_visible_alert, incident_id="REAL-INC-001")
    assert payload["incident_id"] == "REAL-INC-001"


def test_assert_alert_payload_is_clean_rejects_disallowed_keys():
    with pytest.raises(DirtyAlertPayloadError):
        assert_alert_payload_is_clean({"incident_id": "x", "service": "checkout-service", "alert_text": "a", "symptoms": [], "target_service": "payment-service"})


@pytest.mark.parametrize("forbidden", ["chaos-001", "SIGKILL", "process_termination", "injection_spec", "ground_truth_causal_dimensions"])
def test_assert_alert_payload_is_clean_rejects_forbidden_substrings(forbidden):
    with pytest.raises(DirtyAlertPayloadError):
        assert_alert_payload_is_clean(
            {"incident_id": "x", "service": "checkout-service", "alert_text": f"alert mentions {forbidden}", "symptoms": []}
        )


# ---------------------------------------------------------------------------
# M9.6: REAL-INC-004 (chaos-002) / REAL-INC-005 (chaos-003) alert builders
# ---------------------------------------------------------------------------


def test_build_chaos_002_alert_payload_has_only_allowed_keys():
    agent_visible_alert = to_agent_visible_alert(SCENARIOS["chaos-002"])
    payload = build_chaos_002_alert_ingest_payload(agent_visible_alert, incident_id="REAL-INC-004")
    assert set(payload) == ALERT_INGEST_ALLOWED_KEYS


def test_build_chaos_002_alert_payload_never_leaks_fault_mechanism_or_thresholds():
    agent_visible_alert = to_agent_visible_alert(SCENARIOS["chaos-002"])
    payload = build_chaos_002_alert_ingest_payload(agent_visible_alert, incident_id="REAL-INC-004")
    serialized = str(payload).lower()
    for forbidden in ("chaos-002", "latency_injection", "injection_spec", "ground_truth", "chaos controller", "9000ms", "netem"):
        assert forbidden not in serialized


def test_build_chaos_002_alert_payload_service_is_checkout_not_payment():
    scenario = SCENARIOS["chaos-002"]
    agent_visible_alert = to_agent_visible_alert(scenario)
    payload = build_chaos_002_alert_ingest_payload(agent_visible_alert, incident_id="REAL-INC-004")
    assert payload["service"] == scenario.observed_alert_service == "checkout-service"


def test_build_chaos_003_alert_payload_has_only_allowed_keys():
    agent_visible_alert = to_agent_visible_alert(SCENARIOS["chaos-003"])
    payload = build_chaos_003_alert_ingest_payload(agent_visible_alert, incident_id="REAL-INC-005")
    assert set(payload) == ALERT_INGEST_ALLOWED_KEYS


def test_build_chaos_003_alert_payload_never_leaks_fault_mechanism_or_load_profile():
    agent_visible_alert = to_agent_visible_alert(SCENARIOS["chaos-003"])
    payload = build_chaos_003_alert_ingest_payload(agent_visible_alert, incident_id="REAL-INC-005")
    serialized = str(payload).lower()
    for forbidden in ("chaos-003", "resource_pressure", "stress-ng", "supplemental_load_profile", "ground_truth"):
        assert forbidden not in serialized


def test_build_chaos_003_alert_payload_service_is_product_catalog():
    scenario = SCENARIOS["chaos-003"]
    agent_visible_alert = to_agent_visible_alert(scenario)
    payload = build_chaos_003_alert_ingest_payload(agent_visible_alert, incident_id="REAL-INC-005")
    assert payload["service"] == scenario.observed_alert_service == "product-catalog-service"


def test_assert_alert_payload_is_clean_allows_naming_the_payment_dependency():
    # Naming which dependency is failing is realistic operational telemetry
    # (see the M8.5 spec's own example alert) -- only HOW/WHY it failed must
    # never leak.
    assert_alert_payload_is_clean(
        {
            "incident_id": "REAL-INC-001",
            "service": "checkout-service",
            "alert_text": "checkout-service payment dependency calls failing",
            "symptoms": ["checkout-service payment dependency calls failing"],
        }
    )
