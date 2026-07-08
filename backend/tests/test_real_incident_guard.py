"""M8.5 offline tests: the runner must refuse chaos-002 (and anything but
chaos-001) as the first real-incident acceptance scenario while M8.4's
threshold blocker is unresolved."""

import pytest

from chaos.real_incident.guard import (
    BLOCKED_SCENARIO_IDS,
    FIRST_ACCEPTANCE_SCENARIO_ID,
    BlockedScenarioError,
    assert_scenario_allowed_for_m8_5_first_acceptance,
)


def test_chaos_001_is_allowed():
    assert_scenario_allowed_for_m8_5_first_acceptance("chaos-001")  # must not raise


def test_first_acceptance_scenario_id_is_chaos_001():
    assert FIRST_ACCEPTANCE_SCENARIO_ID == "chaos-001"


def test_chaos_002_is_blocked_with_the_threshold_reason():
    with pytest.raises(BlockedScenarioError, match="threshold"):
        assert_scenario_allowed_for_m8_5_first_acceptance("chaos-002")


def test_chaos_002_is_in_the_blocked_registry_with_a_non_empty_reason():
    assert "chaos-002" in BLOCKED_SCENARIO_IDS
    assert BLOCKED_SCENARIO_IDS["chaos-002"].strip() != ""


def test_chaos_003_is_also_blocked_not_silently_treated_as_allowed():
    with pytest.raises(BlockedScenarioError):
        assert_scenario_allowed_for_m8_5_first_acceptance("chaos-003")


def test_unknown_scenario_id_is_blocked():
    with pytest.raises(BlockedScenarioError):
        assert_scenario_allowed_for_m8_5_first_acceptance("chaos-999")
