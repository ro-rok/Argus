"""M6 recovery semantic-provenance validation: reproduces the exact M5 bug shape
(a latency observation of ~323ms compared against an incident-context error-rate
threshold of 0.3%) and proves the deterministic evaluator now refuses the
comparison, plus a positive case showing a compatible comparison still works.

Pure deterministic domain logic + the existing synthetic query_metrics mock --
no Groq/OpenAI/Mongo/Redis required.

Run with:
    .venv\\Scripts\\python.exe backend/scripts/m6_recovery_provenance_check.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent.investigation.tools import query_metrics
from app.domain.recovery import build_metric_observation, evaluate_recovery, resolve_recovery_threshold

INC_001_STATE = {
    "retrieved_chunks": [],
    "alert_text": "PagerDuty: checkout-service 5xx rate above threshold (12% over last 10 min)",
    "symptoms": ["5xx error rate on POST /checkout jumped from ~0.3% to ~12%"],
}


def run_case(title: str, tool_name: str, tool_args: dict, comparison: str):
    print(f"\n--- {title} ---")
    baseline_result = query_metrics.invoke(tool_args) if tool_name == "query_metrics" else None
    baseline_observation = build_metric_observation(tool_name, tool_args, baseline_result)
    print(f"observed metric_semantic:  {baseline_observation.metric_semantic}")
    print(f"observed raw value/unit:   {baseline_observation.value} {baseline_observation.unit}")

    resolved = resolve_recovery_threshold(INC_001_STATE, comparison, baseline_observation)
    print(f"threshold_source:          {resolved.get('threshold_source')}")
    print(f"threshold raw value/unit:  {resolved.get('threshold')} {resolved.get('threshold_unit')}")
    print(f"threshold metric_semantic: {resolved.get('threshold_metric_semantic')}")
    print(f"normalized observed value: {resolved.get('observed_canonical_value')} {resolved.get('observed_canonical_unit')}")
    print(f"normalized threshold:      {resolved.get('threshold_canonical_value')} {resolved.get('threshold_canonical_unit')}")
    print(f"rejected_thresholds:       {resolved.get('rejected_thresholds')}")

    criteria = {
        "tool_name": tool_name,
        "tool_args": tool_args,
        "comparison": resolved["comparison"],
        "threshold": resolved.get("threshold"),
        "threshold_unit": resolved.get("threshold_unit"),
        "threshold_metric_semantic": resolved.get("threshold_metric_semantic"),
        "threshold_source": resolved.get("threshold_source"),
        "baseline_value": baseline_observation.value,
        "baseline_metric_semantic": baseline_observation.metric_semantic,
        "baseline_unit": baseline_observation.unit,
    }
    post_result = query_metrics.invoke(tool_args)
    post_observation = build_metric_observation(tool_name, tool_args, post_result)
    outcome, recovery_result = evaluate_recovery(criteria, post_observation)
    print(f"final deterministic outcome: {outcome}")
    print(f"recovery_result:            {recovery_result}")
    return resolved, outcome


def main():
    print("=== Case 1: M5 bug shape (LLM picks an unrelated 'latency' metric) ===")
    resolved, outcome = run_case(
        "latency observation vs incident-context error-rate threshold",
        "query_metrics",
        {"service": "checkout-service", "metric": "latency", "minutes_back": 30},
        "within_pct",
    )
    bug_reproduced_and_blocked = (
        resolved["threshold_source"] != "incident_context"
        and outcome != "verified_resolution"
        and any(r["value"] == 0.3 and r["reason"] == "metric_semantic_mismatch" for r in resolved["rejected_thresholds"])
    )
    print(f"\nOLD BUG SHAPE NOW IMPOSSIBLE: {bug_reproduced_and_blocked}")

    print("\n\n=== Case 2: compatible observation (LLM picks the actual alerting metric) ===")
    run_case(
        "5xx_error_rate observation vs incident-context error-rate threshold",
        "query_metrics",
        {"service": "checkout-service", "metric": "5xx_error_rate", "minutes_back": 15},
        "lte",
    )


if __name__ == "__main__":
    main()
