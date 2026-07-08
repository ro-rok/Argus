"""M8.5: which scenario is allowed to be the *first* real-incident
acceptance run.

M8.4's live validation proved chaos-001's fault genuinely injects and
restores safely and the real dependency-duration/error-rate signal exists
for chaos-002, but chaos-002's single literal `expected_observable_signals`
endpoint-latency threshold (>=8000ms) is structurally unreachable given
checkout-service's own 3.0s dependency timeout -- the signal gate can never
be satisfied as authored. That is a real, undecided blocker, not something
this pass may silently tune (see ROADMAP.md's M8.4 entry and
`backend/chaos/scenarios/chaos-002.yaml`). Until a human resolves it
(lowering the threshold, adding a heavier load profile, and/or adding an
error-rate-based signal), chaos-002 must never be used as an M8.5
first-acceptance scenario.

chaos-003 was not evaluated for M8.5 at all -- chaos-001 is the only
scenario proven end-to-end (fault injects, expected signal is reached with
real Prometheus data, fault restores) by M8.4, so it is the only one this
guard allows.
"""

from __future__ import annotations

FIRST_ACCEPTANCE_SCENARIO_ID = "chaos-001"

BLOCKED_SCENARIO_IDS: dict[str, str] = {
    "chaos-002": (
        "M8.4 found chaos-002's literal expected_observable_signals endpoint-latency "
        "threshold (>=8000ms) structurally mismatched to checkout-service's own 3.0s "
        "dependency timeout -- endpoint latency can never reach 8000ms given that "
        "config, so the signal gate can never be satisfied as authored. This is a "
        "real, undecided blocker (see ROADMAP.md M8.4); it must not be silently "
        "tuned, and chaos-002 must not be used as an M8.5 first-acceptance scenario "
        "until a human resolves it."
    ),
    "chaos-003": (
        "M8.4 found chaos-003's literal expected_observable_signals endpoint-latency "
        "threshold (>=1500ms) was not reached by this testbed's lightweight load "
        "pattern against a sub-millisecond in-memory lookup under CPU pressure -- "
        "same class of undecided blocker as chaos-002. Not evaluated as an M8.5 "
        "first-acceptance candidate."
    ),
}


class BlockedScenarioError(ValueError):
    """Raised when an M8.5 caller requests a scenario_id that is not the
    approved first-acceptance scenario."""


def assert_scenario_allowed_for_m8_5_first_acceptance(scenario_id: str) -> None:
    """Raises BlockedScenarioError for anything other than
    `FIRST_ACCEPTANCE_SCENARIO_ID`. Checked before any chaos controller or
    ARGUS API/worker process is started."""
    if scenario_id in BLOCKED_SCENARIO_IDS:
        raise BlockedScenarioError(
            f"scenario_id {scenario_id!r} is blocked for M8.5 first acceptance: {BLOCKED_SCENARIO_IDS[scenario_id]}"
        )
    if scenario_id != FIRST_ACCEPTANCE_SCENARIO_ID:
        raise BlockedScenarioError(
            f"M8.5 first acceptance run must use {FIRST_ACCEPTANCE_SCENARIO_ID!r}, got {scenario_id!r}"
        )
