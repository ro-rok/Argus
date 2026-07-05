import re

from app.domain.metrics import MetricObservation, ThresholdCandidate, check_compatibility, infer_metric_semantic

READ_ONLY_VERIFICATION_TOOLS = {"query_metrics", "search_logs", "list_recent_deploys"}
RELATIVE_IMPROVEMENT_FALLBACK_THRESHOLD = 0.80

_RUNBOOK_THRESHOLD_PATTERN = re.compile(
    r"(?:threshold|baseline|target|healthy|normal|acceptable)[^\d%]{0,20}(\d+(?:\.\d+)?)\s*(%)?",
    re.IGNORECASE,
)
_INCIDENT_CONTEXT_THRESHOLD_PATTERN = re.compile(
    r"(?:from|baseline)\s*~?(\d+(?:\.\d+)?)\s*(%)?",
    re.IGNORECASE,
)
_CONTEXT_WINDOW_CHARS = 60


def extract_comparable_value(result: dict):
    if "current" in result:
        return result["current"]
    if "match_count" in result:
        return result["match_count"]
    return None


def build_metric_observation(tool_name: str, tool_args: dict, result: dict) -> MetricObservation | None:
    service = tool_args.get("service", result.get("service", ""))
    if tool_name == "query_metrics" and "current" in result:
        metric_name = result.get("metric", tool_args.get("metric", ""))
        return MetricObservation(
            metric_name=metric_name,
            metric_semantic=result.get("metric_semantic", infer_metric_semantic(metric_name)),
            value=result["current"],
            unit=result.get("unit", ""),
            service=service,
            source_tool=tool_name,
            source_args=dict(tool_args),
        )
    if tool_name == "search_logs" and "match_count" in result:
        return MetricObservation(
            metric_name="log_match_count",
            metric_semantic="error_count",
            value=result["match_count"],
            unit="count",
            service=service,
            source_tool=tool_name,
            source_args=dict(tool_args),
        )
    return None


def _infer_candidate_semantic_and_unit(text: str, match_start: int, match_end: int, had_percent: bool) -> tuple[str | None, str]:
    window = text[max(0, match_start - _CONTEXT_WINDOW_CHARS): match_end + _CONTEXT_WINDOW_CHARS].lower()
    semantic = infer_metric_semantic(window)
    if had_percent:
        return semantic, "%"
    if "ms" in window or "millisecond" in window:
        return semantic, "ms"
    if " second" in window or window.endswith("second"):
        return semantic, "seconds"
    return semantic, ""


def _extract_threshold_candidate(pattern: re.Pattern, text: str, source: str) -> ThresholdCandidate | None:
    match = pattern.search(text)
    if not match:
        return None
    value = float(match.group(1))
    had_percent = bool(match.group(2))
    semantic, unit = _infer_candidate_semantic_and_unit(text, match.start(), match.end(), had_percent)
    return ThresholdCandidate(value=value, unit=unit, metric_semantic=semantic, source=source, source_text=match.group(0))


def threshold_discriminates(comparison: str, threshold, baseline_value) -> bool:
    if threshold is None or not isinstance(baseline_value, (int, float)):
        return False
    if comparison == "lte":
        return not (baseline_value <= threshold)
    if comparison == "gte":
        return not (baseline_value >= threshold)
    return True


def resolve_recovery_threshold(state: dict, comparison: str, observation: MetricObservation | None) -> dict:
    rejected = []
    runbook_text = " ".join(c.get("text", "") for c in state.get("retrieved_chunks", []))
    incident_text = state.get("alert_text", "") + " " + " ".join(state.get("symptoms", []))

    for pattern, text, source in (
        (_RUNBOOK_THRESHOLD_PATTERN, runbook_text, "runbook"),
        (_INCIDENT_CONTEXT_THRESHOLD_PATTERN, incident_text, "incident_context"),
    ):
        candidate = _extract_threshold_candidate(pattern, text, source)
        if candidate is None:
            continue

        if observation is None:
            rejected.append({"value": candidate.value, "source": source, "reason": "no_observation_to_compare"})
            continue

        compatibility = check_compatibility(observation, candidate)
        if not compatibility.compatible:
            rejected.append({"value": candidate.value, "source": source, "reason": compatibility.reason})
            continue

        baseline_canonical = compatibility.observed_canonical_value
        threshold_canonical = compatibility.threshold_canonical_value
        if not threshold_discriminates(comparison, threshold_canonical, baseline_canonical):
            rejected.append({"value": candidate.value, "source": source, "reason": "pre_action_baseline_already_satisfies_threshold"})
            continue

        return {
            "comparison": comparison,
            "threshold": candidate.value,
            "threshold_source": source,
            "threshold_unit": candidate.unit,
            "threshold_metric_semantic": candidate.metric_semantic,
            "observed_canonical_unit": compatibility.observed_canonical_unit,
            "observed_canonical_value": compatibility.observed_canonical_value,
            "threshold_canonical_unit": compatibility.threshold_canonical_unit,
            "threshold_canonical_value": compatibility.threshold_canonical_value,
            "rejected_thresholds": rejected,
        }

    if observation is None or not isinstance(observation.value, (int, float)) or observation.value == 0:
        return {
            "comparison": comparison,
            "threshold": None,
            "threshold_source": "unavailable",
            "rejected_thresholds": rejected,
        }

    return {
        "comparison": "relative_improvement_gte",
        "threshold": RELATIVE_IMPROVEMENT_FALLBACK_THRESHOLD,
        "threshold_source": "heuristic_relative_improvement",
        "threshold_unit": "ratio",
        "threshold_metric_semantic": observation.metric_semantic,
        "rejected_thresholds": rejected,
    }


def evaluate_recovery(criteria: dict, post_observation: MetricObservation | None) -> tuple[str, dict]:
    threshold = criteria.get("threshold")
    comparison = criteria.get("comparison")

    if post_observation is None or threshold is None:
        outcome = "unverified"
        return outcome, {
            "outcome": outcome,
            "reason": "no_post_action_observation" if post_observation is None else "no_resolved_threshold",
            "baseline_value": criteria.get("baseline_value"),
            "post_value": post_observation.value if post_observation else None,
            "comparison": comparison,
            "threshold": threshold,
            "threshold_source": criteria.get("threshold_source"),
        }

    pre_value = criteria.get("baseline_value")
    current_value = post_observation.value

    if comparison == "relative_improvement_gte":
        baseline_candidate = ThresholdCandidate(
            value=pre_value if isinstance(pre_value, (int, float)) else 0.0,
            unit=criteria.get("baseline_unit", post_observation.unit),
            metric_semantic=criteria.get("baseline_metric_semantic"),
            source="captured_baseline",
        )
        compatibility = check_compatibility(post_observation, baseline_candidate)
        if not compatibility.compatible or not isinstance(pre_value, (int, float)):
            outcome = "unverified"
            return outcome, {
                "outcome": outcome,
                "reason": compatibility.reason or "invalid_baseline_for_relative_improvement",
                "baseline_value": pre_value,
                "post_value": current_value,
                "comparison": comparison,
                "threshold": threshold,
                "threshold_source": criteria.get("threshold_source"),
            }

        # `observed_canonical_*` belongs to post_observation (the first arg to
        # check_compatibility above); `threshold_canonical_*` belongs to baseline_candidate
        # (the second arg) -- despite the field name, it is the captured baseline here, not
        # a recovery threshold. Using these instead of raw pre_value/current_value is the
        # actual fix: compatible-but-different units (e.g. baseline in seconds, post in
        # milliseconds) must be compared on the same canonical scale, not as raw numbers.
        baseline_canonical_value = compatibility.threshold_canonical_value
        post_canonical_value = compatibility.observed_canonical_value
        canonical_unit = compatibility.threshold_canonical_unit

        if baseline_canonical_value is None or post_canonical_value is None or baseline_canonical_value == 0:
            outcome = "unverified"
            return outcome, {
                "outcome": outcome,
                "reason": "invalid_canonical_baseline_for_relative_improvement",
                "baseline_value": pre_value,
                "post_value": current_value,
                "comparison": comparison,
                "threshold": threshold,
                "threshold_source": criteria.get("threshold_source"),
            }

        improvement = (baseline_canonical_value - post_canonical_value) / baseline_canonical_value
        outcome = "verified_resolution" if improvement >= threshold else ("partial_recovery" if improvement > 0 else "regressed")
        return outcome, {
            "outcome": outcome,
            "baseline_value": pre_value,
            "post_value": current_value,
            "baseline_canonical_value": baseline_canonical_value,
            "post_canonical_value": post_canonical_value,
            "canonical_unit": canonical_unit,
            "relative_improvement": improvement,
            "comparison": comparison,
            "threshold": threshold,
            "threshold_source": criteria.get("threshold_source"),
        }
    else:
        threshold_candidate = ThresholdCandidate(
            value=threshold,
            unit=criteria.get("threshold_unit", ""),
            metric_semantic=criteria.get("threshold_metric_semantic"),
            source=criteria.get("threshold_source", ""),
        )
        compatibility = check_compatibility(post_observation, threshold_candidate)
        if not compatibility.compatible:
            outcome = "unverified"
            return outcome, {
                "outcome": outcome,
                "reason": compatibility.reason,
                "baseline_value": pre_value,
                "post_value": current_value,
                "comparison": comparison,
                "threshold": threshold,
                "threshold_source": criteria.get("threshold_source"),
            }
        normalized_current = compatibility.observed_canonical_value
        normalized_threshold = compatibility.threshold_canonical_value
        if comparison == "lte":
            met = normalized_current <= normalized_threshold
        elif comparison == "gte":
            met = normalized_current >= normalized_threshold
        else:
            met = abs(normalized_current - normalized_threshold) <= 0.2 * abs(normalized_threshold or 1)
        outcome = "verified_resolution" if met else ("partial_recovery" if pre_value is not None and current_value < pre_value else "regressed")

    return outcome, {
        "outcome": outcome,
        "baseline_value": pre_value,
        "post_value": current_value,
        "comparison": comparison,
        "threshold": threshold,
        "threshold_source": criteria.get("threshold_source"),
    }
