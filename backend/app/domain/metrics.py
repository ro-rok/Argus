from dataclasses import dataclass, field

MetricSemantic = str  # "error_rate" | "latency" | "utilization" | "error_count"

CANONICAL_UNIT_BY_SEMANTIC: dict[str, str] = {
    "error_rate": "percent",
    "latency": "milliseconds",
    "utilization": "percent",
    "error_count": "count",
}

METRIC_NAME_KEYWORDS: dict[str, tuple[str, ...]] = {
    "error_rate": ("error", "5xx", "failure"),
    "latency": ("latency", "p95", "p99", "response_time"),
    "utilization": ("pool", "connection", "saturation"),
}

_UNIT_CONVERSIONS: dict[tuple[str, str], tuple[str, float]] = {
    ("error_rate", "%"): ("percent", 1.0),
    ("error_rate", "percent"): ("percent", 1.0),
    ("error_rate", "ratio"): ("percent", 100.0),
    ("latency", "ms"): ("milliseconds", 1.0),
    ("latency", "milliseconds"): ("milliseconds", 1.0),
    ("latency", "s"): ("milliseconds", 1000.0),
    ("latency", "seconds"): ("milliseconds", 1000.0),
    ("utilization", "% utilized"): ("percent", 1.0),
    ("utilization", "%"): ("percent", 1.0),
    ("utilization", "percent"): ("percent", 1.0),
    ("error_count", "count"): ("count", 1.0),
}


def infer_metric_semantic(metric_name: str) -> str | None:
    metric_l = metric_name.lower()
    for semantic, keywords in METRIC_NAME_KEYWORDS.items():
        if any(keyword in metric_l for keyword in keywords):
            return semantic
    return None


@dataclass
class MetricObservation:
    metric_name: str
    metric_semantic: str | None
    value: float
    unit: str
    service: str
    source_tool: str
    source_args: dict = field(default_factory=dict)


@dataclass
class ThresholdCandidate:
    value: float
    unit: str
    metric_semantic: str | None
    source: str
    source_text: str = ""


def to_canonical(metric_semantic: str | None, unit: str, value: float) -> tuple[str, float] | None:
    if metric_semantic is None:
        return None
    conversion = _UNIT_CONVERSIONS.get((metric_semantic, unit))
    if conversion is None:
        return None
    canonical_unit, factor = conversion
    return canonical_unit, value * factor


@dataclass
class CompatibilityResult:
    compatible: bool
    reason: str | None = None
    observed_canonical_unit: str | None = None
    observed_canonical_value: float | None = None
    threshold_canonical_unit: str | None = None
    threshold_canonical_value: float | None = None


def check_compatibility(observation: MetricObservation, threshold: ThresholdCandidate) -> CompatibilityResult:
    if (
        observation.metric_semantic is None
        or threshold.metric_semantic is None
        or observation.metric_semantic != threshold.metric_semantic
    ):
        return CompatibilityResult(compatible=False, reason="metric_semantic_mismatch")

    observed_canonical = to_canonical(observation.metric_semantic, observation.unit, observation.value)
    threshold_canonical = to_canonical(threshold.metric_semantic, threshold.unit, threshold.value)
    if observed_canonical is None or threshold_canonical is None or observed_canonical[0] != threshold_canonical[0]:
        return CompatibilityResult(compatible=False, reason="unit_mismatch")

    return CompatibilityResult(
        compatible=True,
        observed_canonical_unit=observed_canonical[0],
        observed_canonical_value=observed_canonical[1],
        threshold_canonical_unit=threshold_canonical[0],
        threshold_canonical_value=threshold_canonical[1],
    )
