"""A tiny hand-made experiment bundle: checkout calls fail after step 6."""

from datetime import datetime, timedelta

from argus_lab.bundle import format_time, write_bundle

START = datetime(2026, 1, 1, 12, 0, 0)
STEPS = 12
FAULT_STEP = 6


def stamp(step: int) -> str:
    return format_time(START + timedelta(seconds=5 * step))


def make_bundle(root, *, experiment_id="exp-fixture-001", observed_step=9, extra_log_fields=None):
    logs = []
    for step in range(STEPS):
        failing = FAULT_STEP <= step
        logs.append({
            "timestamp": stamp(step), "level": "INFO", "service": "checkout-service", "message": "dependency_call",
            "event": "dependency_call", "dependency": "payment-service",
            "status_code": "connection_error" if failing else "200", **(extra_log_fields or {}),
        })
    errors = [0] * FAULT_STEP + [8] * (STEPS - FAULT_STEP)
    metrics = {
        "step_seconds": 5,
        "timestamps": [stamp(step) for step in range(STEPS)],
        "series": [
            {"service": "checkout-service", "kind": "http", "requests": [10] * STEPS, "errors": errors,
             "duration_ms": [50] * FAULT_STEP + [500] * (STEPS - FAULT_STEP)},
            {"service": "checkout-service", "kind": "utilization", "value": [20] * STEPS},
        ],
    }
    return write_bundle(
        root,
        manifest={"experiment_id": experiment_id, "origin": "simulated"},
        alert={
            "incident_id": "EXP-FIXTURE-001", "service": "checkout-service",
            "alert_text": "Checkout 5xx rate above threshold", "symptoms": ["5xx rate increased"],
            "fired_at": stamp(8), "observed_until": stamp(observed_step),
        },
        logs=logs,
        metrics=metrics,
        deploys=[{"service": "checkout-service", "version": "v1", "timestamp": stamp(2), "author": "a", "commit_message": "c"}],
        events=[{"at": stamp(FAULT_STEP), "type": "fault_injected", "detail": "SECRET-ANSWER kill"}],
        ground_truth={
            "expected_root_cause_component": "payment-service",
            "expected_symptom_component": "checkout-service",
            "mechanism_summary": "SECRET-ANSWER process termination",
        },
    )
