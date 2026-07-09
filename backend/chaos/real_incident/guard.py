"""M8.5: which scenario is allowed to be the *first* real-incident
acceptance run. M9.6: also the general live-acceptance blocklist
`evaluations.chaos.scorer.build_evaluation_record` gates on (see that
module's `blocked_reason = BLOCKED_SCENARIO_IDS.get(scenario_id)` /
`live_accepted = bool(rules and rules.live_accepted) and blocked_reason is
None` -- a scenario is only ever scored as live-accepted when BOTH
`evaluations.chaos.rules`'s `live_accepted` flag is True AND it is absent
from `BLOCKED_SCENARIO_IDS` below).

M8.4's live validation proved chaos-001's fault genuinely injects and
restores safely and the real dependency-duration/error-rate signal exists
for chaos-002, but chaos-002's single literal `expected_observable_signals`
endpoint-latency threshold (>=8000ms) was structurally unreachable given
checkout-service's own 3.0s dependency timeout -- the signal gate could
never be satisfied as authored. chaos-003 had the same class of problem
(>=1500ms never reached by the testbed's lightweight load pattern). Both
were real, undecided blockers, not something any pass before M9.6 was
allowed to silently tune (see ROADMAP.md's M8.4 entry).

M9.6 resolved both: chaos-002.yaml/chaos-003.yaml were repaired with
measured, evidence-backed acceptance signals (see those files' own inline
provenance comments and docs/progress-notes.md's M9.6 entry for the full
live-characterization trajectories, plus chaos.controller.load_amplifier for
chaos-003's additive bounded concurrent-load profile). `RESOLVED_SCENARIO_
BLOCKERS` below preserves the ORIGINAL M8.4 blocker text verbatim (the exact
strings this module carried through M8.4-M9) so that history is never lost,
while `BLOCKED_SCENARIO_IDS` itself no longer lists them -- they are live-
accepted by the general M8.6/M8.9 evaluators as of M9.6.

`assert_scenario_allowed_for_m8_5_first_acceptance` retains its original,
narrower meaning: which scenario was allowed to be M8.5's *specific* first
real-incident acceptance run, an already-completed, one-time historical
event (chaos-001, via REAL-INC-001). It continues to reject every other
scenario_id -- including the now-unblocked chaos-002/003 -- because that
event only ever used chaos-001 and is not being repeated; it does not gate
REAL-INC-004/005 (M9.6's own new incidents), which call the chaos-002/003
scenarios directly.
"""

from __future__ import annotations

FIRST_ACCEPTANCE_SCENARIO_ID = "chaos-001"

# M9.6: both scenarios below are now live-accepted (see module docstring) --
# this dict is empty by design, not because the concept was removed.
BLOCKED_SCENARIO_IDS: dict[str, str] = {}

# Verbatim preservation of the M8.4-M9 blocker text BLOCKED_SCENARIO_IDS used
# to carry for chaos-002/chaos-003, plus the M9.6 resolution reference.
# Historical record only -- nothing reads this to gate behavior.
RESOLVED_SCENARIO_BLOCKERS: dict[str, dict[str, str]] = {
    "chaos-002": {
        "original_blocker": (
            "M8.4 found chaos-002's literal expected_observable_signals endpoint-latency "
            "threshold (>=8000ms) structurally mismatched to checkout-service's own 3.0s "
            "dependency timeout -- endpoint latency can never reach 8000ms given that "
            "config, so the signal gate can never be satisfied as authored. This is a "
            "real, undecided blocker (see ROADMAP.md M8.4); it must not be silently "
            "tuned, and chaos-002 must not be used as an M8.5 first-acceptance scenario "
            "until a human resolves it."
        ),
        "resolved_in": "M9.6",
        "resolution": (
            "chaos-002.yaml's expected_observable_signals replaced with a measured, "
            "reachable checkout-service latency (>=700ms) + error_rate (>=20%) pair, "
            "reusing the existing Prometheus PromQL templates -- no provider/schema change."
        ),
    },
    "chaos-003": {
        "original_blocker": (
            "M8.4 found chaos-003's literal expected_observable_signals endpoint-latency "
            "threshold (>=1500ms) was not reached by this testbed's lightweight load "
            "pattern against a sub-millisecond in-memory lookup under CPU pressure -- "
            "same class of undecided blocker as chaos-002. Not evaluated as an M8.5 "
            "first-acceptance candidate."
        ),
        "resolved_in": "M9.6",
        "resolution": (
            "chaos-003.yaml gained an additive, bounded supplemental_load_profile "
            "(chaos.controller.load_amplifier, 40 concurrent clients) plus a measured, "
            "reachable latency threshold (>=50ms) isolating the CPU-pressure fault's "
            "own marginal contribution above the load-only baseline."
        ),
    },
}


class BlockedScenarioError(ValueError):
    """Raised when an M8.5 caller requests a scenario_id that is not the
    approved first-acceptance scenario."""


def assert_scenario_allowed_for_m8_5_first_acceptance(scenario_id: str) -> None:
    """Raises BlockedScenarioError for anything other than
    `FIRST_ACCEPTANCE_SCENARIO_ID`. Checked before any chaos controller or
    ARGUS API/worker process is started. Continues to reject chaos-002/003
    even after their M9.6 resolution -- see module docstring."""
    if scenario_id in BLOCKED_SCENARIO_IDS:
        raise BlockedScenarioError(
            f"scenario_id {scenario_id!r} is blocked for M8.5 first acceptance: {BLOCKED_SCENARIO_IDS[scenario_id]}"
        )
    if scenario_id != FIRST_ACCEPTANCE_SCENARIO_ID:
        raise BlockedScenarioError(
            f"M8.5 first acceptance run must use {FIRST_ACCEPTANCE_SCENARIO_ID!r}, got {scenario_id!r}"
        )
