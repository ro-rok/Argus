"""M8.4 typed chaos-execution lifecycle."""

from __future__ import annotations

from enum import Enum


class LifecyclePhase(str, Enum):
    PREPARE = "prepare"
    VERIFY_HEALTHY_BASELINE = "verify_healthy_baseline"
    START_LOAD = "start_load"
    CAPTURE_BASELINE_SIGNALS = "capture_baseline_signals"
    INJECT_FAULT = "inject_fault"
    WAIT_FOR_EXPECTED_SIGNAL = "wait_for_expected_signal"
    MARK_ALERT_READY = "mark_alert_ready"
    RESTORE = "restore"
    VERIFY_RECOVERY = "verify_recovery"
    COMPLETE = "complete"


# Fixed, ordered sequence -- the runner always walks phases in this order
# (RESTORE always runs from a `finally` block regardless of which phase
# raised, so it is not strictly linear at runtime, but this tuple documents
# the intended forward order and is used to pre-populate every phase as
# PENDING before a run starts).
LIFECYCLE_ORDER: tuple[LifecyclePhase, ...] = (
    LifecyclePhase.PREPARE,
    LifecyclePhase.VERIFY_HEALTHY_BASELINE,
    LifecyclePhase.START_LOAD,
    LifecyclePhase.CAPTURE_BASELINE_SIGNALS,
    LifecyclePhase.INJECT_FAULT,
    LifecyclePhase.WAIT_FOR_EXPECTED_SIGNAL,
    LifecyclePhase.MARK_ALERT_READY,
    LifecyclePhase.RESTORE,
    LifecyclePhase.VERIFY_RECOVERY,
    LifecyclePhase.COMPLETE,
)


class PhaseStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"
