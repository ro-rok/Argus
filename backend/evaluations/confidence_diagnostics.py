"""M7.4 confidence repair: evaluation-only diagnostics over a completed run's
persisted confidence components.

Audits whether `app.domain.confidence.score_confidence()`'s components
exhibit genuine variation across incidents, and detects the historical
23/24-scored-incidents-at-exactly-`0.55` modal-collapse pattern mechanically
-- rather than by eyeballing a report. Pure aggregation over already-scored
`IncidentEvaluationRecord` objects; no LLM judge, no live provider call
anywhere in this module.
"""

import statistics
from collections import Counter

from evaluations.schemas import IncidentEvaluationRecord


def _scored_confidences(records: list[IncidentEvaluationRecord]) -> list[float]:
    return [r.deterministic_confidence for r in records if r.deterministic_confidence is not None]


def unique_confidence_values(records: list[IncidentEvaluationRecord]) -> int:
    return len(set(round(v, 6) for v in _scored_confidences(records)))


def confidence_variance(records: list[IncidentEvaluationRecord]) -> float | None:
    values = _scored_confidences(records)
    return statistics.pvariance(values) if len(values) >= 2 else None


def modal_confidence_percentage(records: list[IncidentEvaluationRecord]) -> tuple[float, float] | None:
    """Returns `(modal_value, fraction_of_scored_records_at_that_value)`, or
    `None` if there are no confidence-scored records at all."""
    values = _scored_confidences(records)
    if not values:
        return None
    rounded = [round(v, 3) for v in values]
    counts = Counter(rounded)
    modal_value, modal_count = counts.most_common(1)[0]
    return modal_value, modal_count / len(rounded)


def component_names(records: list[IncidentEvaluationRecord]) -> set[str]:
    names: set[str] = set()
    for r in records:
        if r.confidence_components:
            names.update(k for k, v in r.confidence_components.items() if isinstance(v, (int, float)))
    return names


def _component_values(records: list[IncidentEvaluationRecord], component_name: str) -> list[float]:
    values = []
    for r in records:
        if r.confidence_components and component_name in r.confidence_components:
            v = r.confidence_components[component_name]
            if isinstance(v, (int, float)):
                values.append(float(v))
    return values


def per_component_variance(records: list[IncidentEvaluationRecord]) -> dict[str, float | None]:
    return {name: (statistics.pvariance(vals) if len(vals := _component_values(records, name)) >= 2 else None) for name in sorted(component_names(records))}


def per_component_missing_rate(records: list[IncidentEvaluationRecord]) -> dict[str, float]:
    total = len(records)
    result = {}
    for name in sorted(component_names(records)):
        present = sum(1 for r in records if r.confidence_components and name in r.confidence_components)
        result[name] = (1.0 - present / total) if total else 0.0
    return result


def pairwise_component_correlations(records: list[IncidentEvaluationRecord]) -> dict[tuple[str, str], float | None]:
    names = sorted(component_names(records))
    result: dict[tuple[str, str], float | None] = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            paired = [
                (r.confidence_components[a], r.confidence_components[b])
                for r in records
                if r.confidence_components and a in r.confidence_components and b in r.confidence_components
            ]
            if len(paired) < 2:
                result[(a, b)] = None
                continue
            xs, ys = zip(*paired)
            try:
                result[(a, b)] = statistics.correlation(xs, ys)
            except statistics.StatisticsError:
                result[(a, b)] = None
    return result


def confidence_separation(records: list[IncidentEvaluationRecord], *, group_fn) -> dict:
    """`group_fn(record) -> bool | None` (`None` excludes the record from
    both groups). Returns the mean confidence for the `True` group, the
    `False` group, and their gap (`True` mean minus `False` mean) -- used to
    check confidence separates correct/incorrect, grounded/ungrounded, and
    complete/incomplete predictions, not just that it stays in `[0, 1]`."""
    true_values: list[float] = []
    false_values: list[float] = []
    for r in records:
        if r.deterministic_confidence is None:
            continue
        group = group_fn(r)
        if group is True:
            true_values.append(r.deterministic_confidence)
        elif group is False:
            false_values.append(r.deterministic_confidence)
    true_mean = statistics.fmean(true_values) if true_values else None
    false_mean = statistics.fmean(false_values) if false_values else None
    gap = (true_mean - false_mean) if (true_mean is not None and false_mean is not None) else None
    return {"true_mean": true_mean, "false_mean": false_mean, "gap": gap, "true_count": len(true_values), "false_count": len(false_values)}
