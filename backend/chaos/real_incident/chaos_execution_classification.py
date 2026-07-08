"""M8.5.1: precise classification of a chaos execution's outcome for the
M8.5 run artifact's `safe_error_classifications`.

The M8.5 live run against chaos-001 exposed a real over-broad
classification bug: `chaos_execution_failed` was appended purely because
`ExecutionRecord.final_status == "failed"`, with no regard for *why*. In
that run the fault genuinely injected, the real ARGUS investigation ran
end to end, and restoration genuinely succeeded -- the only reason the
chaos `ExecutionRecord` itself reported `final_status="failed"` was its
own post-restore `VERIFY_RECOVERY` polling window
(`wait_for_sustained_recovery`, `chaos.controller.signal_gate`) expiring
about 30 seconds before the required continuous 60s of satisfied readings
would have completed -- confirmed benign by an independent post-run
`testbed/scripts/preflight.py` pass. `chaos_execution_failed` on that run
was misleading: it reads as "the chaos execution failed," which is not
what happened.

This module is the single place that decides between:
  - no classification at all (the chaos execution was clean), vs.
  - `chaos_recovery_poll_timeout` -- restoration succeeded, the
    independent post-run preflight passed, and the *only* problem the
    chaos `ExecutionRecord` reports is its own post-restore
    sustained-recovery polling window timing out, vs.
  - `chaos_execution_failed` -- anything else that left the run without a
    usable chaos execution: no execution record at all, fault-injection
    failure, restoration failure, an unsafe-target/testbed-label
    rejection, a timeout waiting for the *expected* (fault) signal, a
    failed post-run preflight, or any other controller-level failure.

Reporting/classification only -- this module never re-injects a fault,
never re-runs recovery verification, and never mutates an
`ExecutionRecord`/`RealIncidentRunArtifact`. It does not change chaos
scenario thresholds, grounding semantics, evidence-ID semantics, or any
production agent behavior.
"""

from __future__ import annotations

# The set of chaos.controller.execution_record.ErrorClassification values
# that, by themselves, indicate a benign post-restore polling-window edge
# case rather than a real fault-injection/restoration/controller failure.
# Currently just the one classification `signal_gate.wait_for_sustained_
# recovery` can produce; kept as an explicit set (not a single constant) so
# a future, equally benign post-restore classification can be added here
# without changing the decision logic below.
_BENIGN_POST_RESTORE_CONTROLLER_CLASSIFICATIONS = frozenset({"timeout_waiting_for_recovery"})

CHAOS_RECOVERY_POLL_TIMEOUT = "chaos_recovery_poll_timeout"
CHAOS_EXECUTION_FAILED = "chaos_execution_failed"


def classify_chaos_execution_outcome(
    *,
    execution_record_final_status: str | None,
    restoration_succeeded: bool,
    preflight_after_pass: bool,
    controller_safe_error_classifications: list[str],
) -> str | None:
    """Returns the `SafeErrorClassification` to append for the chaos
    execution's outcome, or `None` if it was clean.

    `execution_record_final_status=None` means no chaos `ExecutionRecord`
    was ever produced (e.g. the run failed before `ChaosController.run()`
    was even reached) -- always `chaos_execution_failed`, never the benign
    recovery-poll-timeout classification.
    """
    if execution_record_final_status is None:
        return CHAOS_EXECUTION_FAILED
    if execution_record_final_status != "failed":
        return None

    classifications = frozenset(controller_safe_error_classifications)
    is_only_benign_post_restore_timeout = bool(classifications) and classifications <= _BENIGN_POST_RESTORE_CONTROLLER_CLASSIFICATIONS

    if restoration_succeeded and preflight_after_pass and is_only_benign_post_restore_timeout:
        return CHAOS_RECOVERY_POLL_TIMEOUT
    return CHAOS_EXECUTION_FAILED
