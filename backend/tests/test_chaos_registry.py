"""M8.1 offline tests for backend/chaos/registry.py -- the scenario-file
loader/validator. No Docker, no Prometheus, no live services."""

import pytest

from chaos.registry import DuplicateScenarioIdError, SCENARIOS_DIR, load_all_scenarios, load_scenario
from chaos.schemas import ChaosScenario


def test_load_all_scenarios_loads_the_three_committed_yaml_files():
    scenarios = load_all_scenarios()
    assert len(scenarios) == 3
    assert set(scenarios.keys()) == {"chaos-001", "chaos-002", "chaos-003"}


def test_each_committed_scenario_has_a_distinct_fault_type():
    scenarios = load_all_scenarios()
    fault_types = {scenario.fault_type for scenario in scenarios.values()}
    assert fault_types == {"process_termination", "latency_injection", "resource_pressure"}


def test_load_scenario_single_file_matches_entry_in_load_all_scenarios():
    scenarios = load_all_scenarios()
    single = load_scenario(SCENARIOS_DIR / "chaos-001.yaml")
    assert single == scenarios["chaos-001"]


def test_load_all_scenarios_returns_chaos_scenario_instances():
    scenarios = load_all_scenarios()
    for scenario in scenarios.values():
        assert isinstance(scenario, ChaosScenario)


def test_registry_rejects_duplicate_scenario_ids(tmp_path):
    (tmp_path / "a.yaml").write_text((SCENARIOS_DIR / "chaos-001.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    duplicate_text = (SCENARIOS_DIR / "chaos-002.yaml").read_text(encoding="utf-8").replace("chaos-002", "chaos-001")
    (tmp_path / "b.yaml").write_text(duplicate_text, encoding="utf-8")
    with pytest.raises(DuplicateScenarioIdError):
        load_all_scenarios(tmp_path)


def test_registry_scenario_ids_stable_across_reload():
    first = load_all_scenarios()
    second = load_all_scenarios()
    assert set(first.keys()) == set(second.keys())
    for scenario_id in first:
        assert first[scenario_id] == second[scenario_id]


def test_registry_propagates_validation_error_for_malformed_scenario_file(tmp_path):
    (tmp_path / "broken.yaml").write_text("scenario_id: not-a-full-scenario\n", encoding="utf-8")
    with pytest.raises(Exception):
        load_all_scenarios(tmp_path)
