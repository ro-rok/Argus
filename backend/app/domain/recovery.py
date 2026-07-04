import re


READ_ONLY_VERIFICATION_TOOLS = {"query_metrics", "search_logs", "list_recent_deploys"}
RELATIVE_IMPROVEMENT_FALLBACK_THRESHOLD = 0.80

_RUNBOOK_THRESHOLD_PATTERN = re.compile(
    r"(?:threshold|baseline|target|healthy|normal|acceptable)[^\d%]{0,20}(\d+(?:\.\d+)?)\s*%?",
    re.IGNORECASE,
)
_INCIDENT_CONTEXT_THRESHOLD_PATTERN = re.compile(
    r"(?:from|baseline)\s*~?(\d+(?:\.\d+)?)\s*%?",
    re.IGNORECASE,
)


def extract_comparable_value(result: dict):
    if "current" in result:
        return result["current"]
    if "match_count" in result:
        return result["match_count"]
    return None


def threshold_discriminates(comparison: str, threshold, baseline_value) -> bool:
    if threshold is None or not isinstance(baseline_value, (int, float)):
        return False
    if comparison == "lte":
        return not (baseline_value <= threshold)
    if comparison == "gte":
        return not (baseline_value >= threshold)
    return True


def resolve_recovery_threshold(state: dict, comparison: str, baseline_value) -> dict:
    rejected = []
    runbook_text = " ".join(c.get("text", "") for c in state.get("retrieved_chunks", []))
    match = _RUNBOOK_THRESHOLD_PATTERN.search(runbook_text)
    if match:
        candidate = float(match.group(1))
        if threshold_discriminates(comparison, candidate, baseline_value):
            return {"comparison": comparison, "threshold": candidate, "threshold_source": "runbook", "rejected_thresholds": rejected}
        rejected.append({"value": candidate, "source": "runbook", "reason": "pre_action_baseline_already_satisfies_threshold"})

    incident_text = state.get("alert_text", "") + " " + " ".join(state.get("symptoms", []))
    match = _INCIDENT_CONTEXT_THRESHOLD_PATTERN.search(incident_text)
    if match:
        candidate = float(match.group(1))
        if threshold_discriminates(comparison, candidate, baseline_value):
            return {"comparison": comparison, "threshold": candidate, "threshold_source": "incident_context", "rejected_thresholds": rejected}
        rejected.append({"value": candidate, "source": "incident_context", "reason": "pre_action_baseline_already_satisfies_threshold"})

    if not isinstance(baseline_value, (int, float)) or baseline_value == 0:
        return {"comparison": comparison, "threshold": None, "threshold_source": "unavailable", "rejected_thresholds": rejected}

    return {
        "comparison": "relative_improvement_gte",
        "threshold": RELATIVE_IMPROVEMENT_FALLBACK_THRESHOLD,
        "threshold_source": "heuristic_relative_improvement",
        "rejected_thresholds": rejected,
    }


def evaluate_recovery(criteria: dict, post_result: dict) -> tuple[str, dict]:
    current_value = extract_comparable_value(post_result)
    threshold = criteria.get("threshold")
    comparison = criteria.get("comparison")
    pre_value = criteria.get("baseline_value")
    if current_value is None or threshold is None:
        outcome = "unverified"
    elif comparison == "relative_improvement_gte":
        if not isinstance(pre_value, (int, float)) or pre_value == 0:
            outcome = "unverified"
        else:
            improvement = (pre_value - current_value) / pre_value
            outcome = "verified_resolution" if improvement >= threshold else ("partial_recovery" if improvement > 0 else "regressed")
    else:
        if comparison == "lte":
            met = current_value <= threshold
        elif comparison == "gte":
            met = current_value >= threshold
        else:
            met = abs(current_value - threshold) <= 0.2 * abs(threshold or 1)
        outcome = "verified_resolution" if met else ("partial_recovery" if pre_value is not None and current_value < pre_value else "regressed")

    return outcome, {
        "outcome": outcome,
        "baseline_value": pre_value,
        "post_value": current_value,
        "comparison": comparison,
        "threshold": threshold,
        "threshold_source": criteria.get("threshold_source"),
    }
