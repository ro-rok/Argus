"""M8.4 offline tests for the per-fault-type drivers, against FakeDockerClient."""

import pytest

from chaos.controller.faults import (
    ProcessTerminationDriver,
    LatencyInjectionDriver,
    ResourcePressureDriver,
    get_driver,
)
from chaos.registry import load_all_scenarios
from tests.chaos_controller_fakes import FakeDockerClient

SCENARIOS = load_all_scenarios()


def test_get_driver_returns_the_right_type():
    assert isinstance(get_driver("process_termination"), ProcessTerminationDriver)
    assert isinstance(get_driver("latency_injection"), LatencyInjectionDriver)
    assert isinstance(get_driver("resource_pressure"), ResourcePressureDriver)


def test_process_termination_inject_and_restore_round_trip():
    scenario = SCENARIOS["chaos-001"]
    docker = FakeDockerClient()
    driver = get_driver(scenario.fault_type)

    assert driver.detect_active(docker, scenario) is False
    driver.inject(docker, scenario)
    assert docker.containers["payment-service"]["running"] is False
    assert docker.containers["payment-service"]["restart_policy"] == "no"
    assert driver.detect_active(docker, scenario) is True

    driver.restore(docker, scenario)
    assert docker.containers["payment-service"]["running"] is True
    assert docker.containers["payment-service"]["restart_policy"] == "unless-stopped"
    assert driver.detect_active(docker, scenario) is False


def test_process_termination_cleanup_active_starts_a_preexisting_stopped_container():
    scenario = SCENARIOS["chaos-001"]
    docker = FakeDockerClient()
    docker.containers["payment-service"]["running"] = False
    driver = get_driver(scenario.fault_type)

    driver.cleanup_active(docker, scenario)
    assert docker.containers["payment-service"]["running"] is True


def test_latency_injection_inject_and_restore_round_trip():
    scenario = SCENARIOS["chaos-002"]
    docker = FakeDockerClient()
    driver = get_driver(scenario.fault_type)

    assert driver.detect_active(docker, scenario) is False
    driver.inject(docker, scenario)
    assert docker.netem_active["payment-service"] is True
    assert driver.detect_active(docker, scenario) is True

    driver.restore(docker, scenario)
    assert docker.netem_active["payment-service"] is False
    assert driver.detect_active(docker, scenario) is False


def test_latency_injection_restore_is_idempotent_when_nothing_active():
    scenario = SCENARIOS["chaos-002"]
    docker = FakeDockerClient()
    driver = get_driver(scenario.fault_type)
    driver.restore(docker, scenario)  # must not raise even though nothing was injected


def test_latency_injection_cleanup_active_removes_a_preexisting_netem_qdisc():
    scenario = SCENARIOS["chaos-002"]
    docker = FakeDockerClient()
    docker.netem_active["payment-service"] = True
    driver = get_driver(scenario.fault_type)

    driver.cleanup_active(docker, scenario)
    assert docker.netem_active["payment-service"] is False


def test_resource_pressure_inject_and_restore_round_trip():
    scenario = SCENARIOS["chaos-003"]
    docker = FakeDockerClient()
    driver = get_driver(scenario.fault_type)

    assert driver.detect_active(docker, scenario) is False
    driver.inject(docker, scenario)
    assert docker.stress_active["product-catalog-service"] is True
    stress_call = [c for c in docker.calls if c[0] == "exec_detached"][0]
    assert stress_call[2][0] == "stress-ng"
    assert "--cpu-load" in stress_call[2]

    driver.restore(docker, scenario)
    assert docker.stress_active["product-catalog-service"] is False


def test_resource_pressure_cleanup_active_stops_a_preexisting_stress_process():
    scenario = SCENARIOS["chaos-003"]
    docker = FakeDockerClient()
    docker.stress_active["product-catalog-service"] = True
    driver = get_driver(scenario.fault_type)

    driver.cleanup_active(docker, scenario)
    assert docker.stress_active["product-catalog-service"] is False


def test_resource_pressure_restore_is_idempotent_when_nothing_active():
    scenario = SCENARIOS["chaos-003"]
    docker = FakeDockerClient()
    driver = get_driver(scenario.fault_type)
    driver.restore(docker, scenario)  # must not raise
