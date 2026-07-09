"""M8.5 offline tests: the runner must refuse anything but chaos-001 as the
*first* real-incident acceptance scenario -- a historical, already-completed,
one-time event (REAL-INC-001) this guard continues to gate exactly as
originally scoped, even after M9.6 resolved chaos-002/003's separate
threshold blockers for general live acceptance (see
test_real_incident_guard_m9_6_resolution.py)."""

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


def test_chaos_002_is_still_rejected_for_m8_5_first_acceptance_specifically():
    """M8.5's first-acceptance event already happened, with chaos-001 only --
    this stays true regardless of chaos-002's own M9.6 resolution."""
    with pytest.raises(BlockedScenarioError, match="chaos-001"):
        assert_scenario_allowed_for_m8_5_first_acceptance("chaos-002")


def test_chaos_003_is_also_still_rejected_for_m8_5_first_acceptance():
    with pytest.raises(BlockedScenarioError):
        assert_scenario_allowed_for_m8_5_first_acceptance("chaos-003")


def test_blocked_scenario_ids_is_empty_after_m9_6_resolution():
    """Both chaos-002 and chaos-003 were removed from the active blocklist
    once M9.6 resolved their threshold blockers -- see
    test_real_incident_guard_m9_6_resolution.py for the historical-record
    proof this was a documented resolution, not silent deletion."""
    assert BLOCKED_SCENARIO_IDS == {}


def test_unknown_scenario_id_is_blocked():
    with pytest.raises(BlockedScenarioError):
        assert_scenario_allowed_for_m8_5_first_acceptance("chaos-999")
