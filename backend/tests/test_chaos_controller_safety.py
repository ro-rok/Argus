"""M8.4 offline tests: hardcoded safety allowlist enforcement."""

import pytest

from chaos.controller.safety import (
    ALLOWED_TARGET_CONTAINERS,
    FORBIDDEN_CONTAINERS,
    UnsafeChaosTargetError,
    UnsupportedChaosActionError,
    assert_action_allowed,
    assert_target_container_is_safe,
    assert_testbed_label_present,
)


def test_allowed_target_containers_are_exactly_the_three_scenario_targets():
    assert ALLOWED_TARGET_CONTAINERS == {"payment-service", "product-catalog-service"}


def test_forbidden_containers_include_argus_production_and_datastore_services():
    for name in ("argus-api", "argus-worker", "mongo", "mongodb", "redis", "prometheus"):
        assert name in FORBIDDEN_CONTAINERS


def test_allowlisted_target_passes():
    assert_target_container_is_safe("payment-service", scenario_safety_allowlist=["payment-service"])


@pytest.mark.parametrize("container", ["argus-api", "argus-worker", "mongo", "redis", "prometheus", "gateway", "checkout-service"])
def test_forbidden_container_is_rejected_even_if_scenario_claims_it(container):
    with pytest.raises(UnsafeChaosTargetError):
        assert_target_container_is_safe(container, scenario_safety_allowlist=[container])


def test_container_outside_hardcoded_allowlist_is_rejected():
    with pytest.raises(UnsafeChaosTargetError):
        assert_target_container_is_safe("some-new-service", scenario_safety_allowlist=["some-new-service"])


def test_container_not_in_scenarios_own_safety_allowlist_is_rejected():
    with pytest.raises(UnsafeChaosTargetError):
        assert_target_container_is_safe("payment-service", scenario_safety_allowlist=["product-catalog-service"])


def test_action_allowed_for_matching_fault_type():
    assert_action_allowed("process_termination", "kill")
    assert_action_allowed("latency_injection", "tc_add_netem")
    assert_action_allowed("resource_pressure", "stress_start")


def test_unsupported_action_rejected_for_known_fault_type():
    with pytest.raises(UnsupportedChaosActionError):
        assert_action_allowed("process_termination", "delete_volume")


def test_unknown_fault_type_rejected():
    with pytest.raises(UnsupportedChaosActionError):
        assert_action_allowed("nonexistent_fault_type", "kill")


def test_action_from_one_fault_type_is_not_allowed_under_another():
    with pytest.raises(UnsupportedChaosActionError):
        assert_action_allowed("resource_pressure", "kill")


def test_testbed_label_required():
    assert_testbed_label_present("payment-service", {"argus.testbed": "true"})
    with pytest.raises(UnsafeChaosTargetError):
        assert_testbed_label_present("payment-service", {"argus.testbed": "false"})
    with pytest.raises(UnsafeChaosTargetError):
        assert_testbed_label_present("payment-service", {})
