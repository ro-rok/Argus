"""Compares telemetry with its own earlier behaviour (`ARGUS_BASELINE_V1`).

Pure arithmetic over 5-second buckets. The baseline is the first minute that was
retained; everything after it is examined for a *sustained* departure, so one bad
reading is not degradation. Nothing after the investigation's "now" is ever
passed in, and a signal without enough data is `unavailable`, never normal.

This is the diagnostic view. Retrospective comparison of fault and recovery
periods needs the fault's timing, which an investigation must not know.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

BASELINE_VERSION = "ARGUS_BASELINE_V1"
BASELINE_SECONDS = 60
MIN_BASELINE_BUCKETS = 6
#: Consecutive buckets over the threshold before a signal counts as degraded.
SUSTAINED_BUCKETS = 3

DEGRADED = "degraded"
NORMAL = "normal"
UNAVAILABLE = "unavailable"

#: `(value, baseline) -> is this bucket abnormal?`
THRESHOLDS: dict[str, Callable[[float, float], bool]] = {
    "error_rate": lambda value, base: value >= max(5.0, 3 * base),
    "latency_ms": lambda value, base: value >= max(2 * base, base + 50),
    "utilization_percent": lambda value, base: value >= 80 and value >= base + 30,
}
UNITS = {"error_rate": "%", "latency_ms": "ms", "utilization_percent": "% of CPU limit"}

#: One bucket: when it was, the numerator and the weight (requests, or 1).
Bucket = tuple[datetime, float, float]


def _mean(buckets: list[Bucket]) -> float | None:
    weight = sum(b[2] for b in buckets)
    return sum(b[1] for b in buckets) / weight if weight > 0 else None


def compare(signal: str, buckets: list[Bucket]) -> dict:
    """`buckets` must be in time order and hold only times with data."""
    unavailable = {"status": UNAVAILABLE, "unit": UNITS[signal]}
    # An error rate arrives as failures over requests and is read as a percentage.
    scale = 100 if signal == "error_rate" else 1
    buckets = [(at, total * scale, weight) for at, total, weight in buckets if weight > 0]
    if not buckets:
        return {**unavailable, "reason": "no data recorded"}
    split = buckets[0][0] + timedelta(seconds=BASELINE_SECONDS)
    before = [b for b in buckets if b[0] < split]
    after = [b for b in buckets if b[0] >= split]
    if len(before) < MIN_BASELINE_BUCKETS or len(after) < SUSTAINED_BUCKETS:
        return {**unavailable, "reason": "not enough data for a baseline and a period to compare with it"}

    base = _mean(before)
    abnormal = [THRESHOLDS[signal](b[1] / b[2], base) for b in after]
    runs: list[Bucket] = []
    first: datetime | None = None
    start = 0
    for index, flag in enumerate([*abnormal, False]):
        if flag:
            continue
        if index - start >= SUSTAINED_BUCKETS:
            runs.extend(after[start:index])
            first = first or after[start][0]
        start = index + 1

    shown = runs or after
    return {
        "status": DEGRADED if runs else NORMAL,
        "unit": UNITS[signal],
        "baseline": round(base, 2),
        "observed": round(_mean(shown), 2),
        "abnormal_seconds": len(runs) * 5,
        "onset": first.strftime("%Y-%m-%dT%H:%M:%S") if first else None,
        "still_abnormal": bool(runs) and abnormal[-1],
    }
