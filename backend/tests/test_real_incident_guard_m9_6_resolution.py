"""M9.6: proves chaos-002/chaos-003's original M8.4 blocker text is
preserved as an honest historical record even though both scenarios are now
live-accepted -- the milestone rule is "document the old blocker," never
"pretend it never existed."""

from chaos.real_incident.guard import BLOCKED_SCENARIO_IDS, RESOLVED_SCENARIO_BLOCKERS


def test_chaos_002_original_blocker_is_documented_verbatim():
    entry = RESOLVED_SCENARIO_BLOCKERS["chaos-002"]
    assert "8000ms" in entry["original_blocker"]
    assert "3.0s dependency timeout" in entry["original_blocker"]
    assert entry["resolved_in"] == "M9.6"
    assert entry["resolution"].strip() != ""


def test_chaos_003_original_blocker_is_documented_verbatim():
    entry = RESOLVED_SCENARIO_BLOCKERS["chaos-003"]
    assert "1500ms" in entry["original_blocker"]
    assert "not reached" in entry["original_blocker"]
    assert entry["resolved_in"] == "M9.6"
    assert entry["resolution"].strip() != ""


def test_resolved_blockers_are_no_longer_active():
    """The historical record and the active blocklist are deliberately
    different collections -- a scenario_id can appear in one without the
    other."""
    assert "chaos-002" not in BLOCKED_SCENARIO_IDS
    assert "chaos-003" not in BLOCKED_SCENARIO_IDS
    assert "chaos-002" in RESOLVED_SCENARIO_BLOCKERS
    assert "chaos-003" in RESOLVED_SCENARIO_BLOCKERS
