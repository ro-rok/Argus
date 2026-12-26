"""Scores stored diagnoses by the rules in `evaluations/heldout/PROTOCOL.md`.

Deterministic, and the same for every configuration. It reads a finished run's
files and the bundle's ground truth; it never runs a model.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from argus_lab.bundle import load_ground_truth

SCORE_VERSION = "ARGUS_HELDOUT_SCORE_V1"

_SERVICE = re.compile(r"\b(?:[a-z]+-)+service\b|\bgateway\b")
ASSERTING = ("confirmed_cause", "plausible_hypothesis")
_UNSUPPORTED = ("unsupported", "contradicted", "insufficient_evidence")

#: First match wins. The order and words are frozen with the protocol.
MECHANISM_RULES = (
    ("resource", r"cpu|resource|saturat|utili[sz]ation|throttl|memory|pressure"),
    ("unavailable", r"refus|connection (error|reset)|connection_error|unreachable|unavailable|is down|went down|killed|terminat|crash|not (reachable|responding|running)"),
    ("latency", r"latency|slow|delay|time[- ]?out|timed out|timeout"),
)
TRUTH_CLASSES = {
    "dependency_failure": "unavailable",
    "process_termination": "unavailable",
    "network_latency": "latency",
    "latency_injection": "latency",
    "cpu_saturation": "resource",
    "resource_pressure": "resource",
}


def mechanism_class(text: str | None) -> str | None:
    if not text:
        return None
    return next((name for name, pattern in MECHANISM_RULES if re.search(pattern, text, re.IGNORECASE)), "other")


def _component(value: str | None) -> str | None:
    named = sorted(set(_SERVICE.findall((value or "").lower())))
    return named[0] if len(named) == 1 else None


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def asserted(summary: dict) -> tuple[str | None, str | None, str | None]:
    """`(component, mechanism text, outcome status)` the run stands behind."""
    hypothesis = summary.get("hypothesis") or {}
    component = _component((hypothesis.get("root_cause_component") or {}).get("value"))
    mechanism = (hypothesis.get("failure_mechanism") or {}).get("value")
    outcome = summary.get("outcome")
    if not outcome:
        return component, mechanism if component else None, None
    status = outcome.get("status")
    if status not in ASSERTING:
        return None, None, status
    named = _component(outcome.get("root_cause_component"))
    return named, outcome.get("failure_mechanism") if named else None, status


def score_run(bundle: Path, diagnosis_id: str) -> dict:
    folder = Path(bundle) / "diagnoses" / diagnosis_id
    truth = load_ground_truth(Path(bundle))
    summary = _read(folder / "hypothesis.json")
    audit = _read(folder / "audit.json")
    evidence = _read(folder / "evidence.json")
    trace = _read(folder / "trace.json")

    expected = truth.get("expected_root_cause_component")
    expected_outcome = truth.get("expected_outcome") or ("cause" if expected else "no_fault")
    component, mechanism, status = asserted(summary)
    hypothesis = summary.get("hypothesis") or {}
    verdicts = {claim["field"]: claim["verdict"] for claim in audit["claims"]}
    claims = [] if component is None else list(verdicts.values())
    correct = expected is not None and component == expected
    want_class = TRUTH_CLASSES.get(truth.get("fault_type"))

    calls = evidence.get("tool_evidence", [])
    failed = set(audit.get("failed_calls", [])) | set(audit.get("rejected_calls", []))
    empty = set(audit.get("empty_calls", []))
    ids = [c.get("evidence_id") for c in calls]
    usage = trace.get("usage") or {}
    models = usage.get("by_model") or {}

    return {
        "contract_version": SCORE_VERSION,
        "case": Path(bundle).name,
        "diagnosis_id": diagnosis_id,
        "category": truth.get("category"),
        "expected_component": expected,
        "expected_outcome": expected_outcome,
        "status": status,
        "asserted_component": component,
        "hypothesis_component": _component((hypothesis.get("root_cause_component") or {}).get("value")),
        "asserted_mechanism": mechanism,
        "root_cause_correct": correct if expected else None,
        "symptom_correct": _component((hypothesis.get("symptom_component") or {}).get("value"))
        == truth.get("expected_symptom_component"),
        "mechanism_correct": (component is not None and mechanism_class(mechanism) == want_class) if expected else None,
        "evidence_supported": (correct and verdicts.get("root_cause_component") == "supported") if expected else None,
        "claims_asserted": len(claims),
        "claims_unsupported": sum(1 for v in claims if v in _UNSUPPORTED),
        "claims_needing_judgment": sum(1 for v in claims if v == "needs_semantic_judgment"),
        "healthy_false_positive": (component is not None) if expected_outcome == "no_fault" else None,
        "appropriate_abstention": (
            component is None if expected_outcome == "no_fault"
            else component is None or status == "plausible_hypothesis" if expected_outcome == "abstain"
            else None
        ),
        "hedged": expected_outcome == "abstain" and status == "plausible_hypothesis",
        "incorrect_abstention": (component is None) if expected_outcome == "cause" else None,
        "confident_and_wrong": component is not None and component != expected and status in (None, "confirmed_cause"),
        "tool_calls": len(calls),
        "tool_calls_completed": sum(1 for i in ids if i not in failed),
        "tool_calls_with_data": sum(1 for i in ids if i not in failed and i not in empty),
        "model_calls": sum(row["calls"] for row in models.values()),
        "input_tokens": sum(row["input_tokens"] for row in models.values()),
        "output_tokens": sum(row["output_tokens"] for row in models.values()),
        "estimated_cost_usd": usage.get("estimated_cost_usd", 0.0),
        "duration_seconds": trace.get("duration_seconds"),
        "models": sorted(models),
    }


_RATES = (
    "root_cause_correct", "symptom_correct", "mechanism_correct", "evidence_supported",
    "healthy_false_positive", "appropriate_abstention", "incorrect_abstention", "confident_and_wrong",
)
_TOTALS = (
    "claims_asserted", "claims_unsupported", "claims_needing_judgment", "tool_calls", "tool_calls_completed",
    "tool_calls_with_data", "model_calls", "input_tokens", "output_tokens", "estimated_cost_usd", "duration_seconds",
)


def summarize(rows: list[dict]) -> dict:
    """Counts with their denominators; a case a metric does not apply to is not counted."""
    result: dict = {"runs": len(rows)}
    for name in _RATES:
        applicable = [row[name] for row in rows if row[name] is not None]
        result[name] = {"count": sum(1 for value in applicable if value), "of": len(applicable)}
    for name in _TOTALS:
        result[name] = round(sum(row[name] or 0 for row in rows), 6)
    return result
