"""Scores a finished hypothesis against an experiment's ground truth.

Only component attribution is scored deterministically. Mechanism wording needs
a semantic judge or a person, and is reported as not scored.
"""

from __future__ import annotations

import re

EVALUATION_VERSION = "ARGUS_EXPERIMENT_EVALUATION_V1"

_SERVICE = re.compile(r"\b(?:[a-z]+-)+service\b|\bgateway\b")


def _component(hypothesis: dict | None, field: str, expected: str | None) -> dict:
    assertion = (hypothesis or {}).get(field) or {}
    value = str(assertion.get("value", ""))
    named = sorted(set(_SERVICE.findall(value.lower())))
    if not value:
        outcome = "no_answer"
    elif expected is None:
        outcome = "false_positive" if named else "no_component_named"
    elif named == [expected]:
        outcome = "correct"
    else:
        outcome = "incorrect"
    return {"expected": expected, "answered": value or None, "outcome": outcome}


def evaluate(hypothesis: dict | None, ground_truth: dict) -> dict:
    return {
        "contract_version": EVALUATION_VERSION,
        "root_cause_component": _component(hypothesis, "root_cause_component", ground_truth.get("expected_root_cause_component")),
        "symptom_component": _component(hypothesis, "symptom_component", ground_truth.get("expected_symptom_component")),
        "failure_mechanism": {
            "expected": ground_truth.get("mechanism_summary"),
            "answered": ((hypothesis or {}).get("failure_mechanism") or {}).get("value"),
            "outcome": "not_scored_deterministically",
        },
    }
