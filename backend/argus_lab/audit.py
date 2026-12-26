"""Deterministic claim-by-claim audit of a causal hypothesis.

It checks only what can be checked without judgement: whether the cited items
observed anything, whether they show the named component misbehaving, and one
narrow contradiction. Everything else is reported as needing semantic
judgement. It never decides that a mechanism is correct.
"""

from __future__ import annotations

import json
import re

from app.domain.observation import EMPTY, FAILED, OBSERVED, REJECTED, RUNBOOK, classify_evidence

AUDIT_VERSION = "ARGUS_CLAIM_AUDIT_V1"

SUPPORTED = "supported"
UNSUPPORTED = "unsupported"
CONTRADICTED = "contradicted"
INSUFFICIENT = "insufficient_evidence"
NEEDS_JUDGMENT = "needs_semantic_judgment"

CLAIM_FIELDS = (
    "symptom_component", "root_cause_component", "failure_mechanism", "causal_consequence",
    "triggering_change_or_condition", "dependency_or_resource", "affected_component",
)

#: A low average over a long window can hide a short spike, so only a reading
#: over a short window can contradict a claim of errors.
CONTRADICTION_MAX_WINDOW_MINUTES = 5

_SERVICE = re.compile(r"\b(?:[a-z]+-)+service\b|\bgateway\b")
_RENDERED_LINE = re.compile(r"^\S+ (?P<service>\S+): (?P<message>\S+) (?P<extra>\{.*\})$")
_SIGNAL_NAMES = {"error_rate": "failure rate", "latency_ms": "latency", "utilization_percent": "CPU utilization"}
_ERROR_WORDS = re.compile(r"\berror|\bfail|\b5\d\d\b|\bunavailable|\bunreachable", re.IGNORECASE)


def _failing(status) -> bool:
    text = str(status)
    return text in ("connection_error", "timeout") or (len(text) == 3 and text.startswith("5"))


def anomalies(entry: dict) -> list[dict]:
    """What one tool result shows going wrong. `relation` is `calls_to` when a
    caller's requests to the component failed (evidence about the component),
    or `own` for the component's own metrics and responses."""
    result = entry.get("result")
    if not isinstance(result, dict):
        return []
    found: dict[tuple, dict] = {}

    def add(service, relation, detail, caller=None):
        found.setdefault((service, relation, caller), {"service": service, "relation": relation, "caller": caller, "detail": detail})

    if entry.get("tool") == "compare_service":
        for signal, info in (result.get("signals") or {}).items():
            if info.get("status") == "degraded":
                add(result.get("service"), "own", f"{_SIGNAL_NAMES.get(signal, signal)} {info['observed']:g} {info['unit']} against a baseline of {info['baseline']:g}")
    elif entry.get("tool") == "compare_dependency":
        if result.get("status") == "degraded":
            signals = result.get("signals") or {}
            shown = ", ".join(
                f"{_SIGNAL_NAMES.get(name, name)} {info['observed']:g} {info['unit']} against {info['baseline']:g}"
                for name, info in signals.items() if info.get("status") == "degraded"
            )
            add(result.get("dependency"), "calls_to", f"calls from {result.get('service')} degraded ({shown})", result.get("service"))
    elif entry.get("tool") == "query_metrics":
        current, baseline = result.get("current"), result.get("baseline")
        semantic, service = result.get("metric_semantic"), result.get("service")
        if isinstance(current, (int, float)):
            if semantic == "error_rate" and current >= 5 and (baseline is None or current > 2 * baseline):
                add(service, "own", f"error rate {current:.1f}%")
            elif semantic == "latency" and (
                (baseline is not None and current > max(2 * baseline, baseline + 100)) or current >= 1000
            ):
                add(service, "own", f"latency {current:.0f} ms")
            elif semantic == "utilization" and current >= 80:
                add(service, "own", f"CPU utilization {current:.0f}% of limit")
    elif entry.get("tool") == "search_logs":
        for line in result.get("log_lines") or []:
            match = _RENDERED_LINE.match(line) if isinstance(line, str) else None
            if not match:
                continue
            try:
                extra = json.loads(match["extra"])
            except json.JSONDecodeError:
                continue
            if not _failing(extra.get("status_code")):
                continue
            if match["message"] == "dependency_call" and extra.get("dependency"):
                add(extra["dependency"], "calls_to", f"calls from {match['service']} returned {extra['status_code']}", match["service"])
            elif match["message"] == "http_request":
                add(match["service"], "own", f"responded {extra['status_code']}")
    return list(found.values())


def _component_verdict(field: str, value: str, cited: list[dict]) -> tuple[str, str]:
    named = set(_SERVICE.findall(value.lower()))
    if len(named) != 1:
        return NEEDS_JUDGMENT, "The claim does not name exactly one service."
    service = next(iter(named))
    shown = [a for item in cited for a in item["anomalies"]]
    to_it = [a for a in shown if a["service"] == service and a["relation"] == "calls_to"]
    own = [a for a in shown if a["service"] == service and a["relation"] == "own"]

    if field == "root_cause_component":
        if to_it:
            return SUPPORTED, f"Cited observations show {to_it[0]['detail']}."
        # A service's own errors say little if its calls elsewhere are failing.
        if any(a["relation"] == "calls_to" and a["caller"] == service for a in shown):
            return UNSUPPORTED, f"The cited errors on {service} coincide with its calls to another service failing."
        if own:
            return NEEDS_JUDGMENT, f"Cited observations show {own[0]['detail']}, which alone does not establish a root cause."
    elif own or to_it:
        return SUPPORTED, f"Cited observations show {(own or to_it)[0]['detail']}."
    note = ""
    if any(item["tool"] == "query_metrics" and item["result"].get("baseline") is None for item in cited):
        note = " A metric reading with no baseline cannot show that a value is unusual."
    return UNSUPPORTED, f"No cited observation shows anything wrong with {service}.{note}"


def _error_contradiction(value: str, cited: list[dict]) -> str | None:
    named = set(_SERVICE.findall(value.lower()))
    if len(named) != 1 or not _ERROR_WORDS.search(value):
        return None
    service = next(iter(named))
    observed = [item for item in cited if item["kind"] == OBSERVED]
    if not observed:
        return None
    for item in observed:
        result = item["result"]
        if not (
            item["tool"] == "query_metrics" and result.get("metric_semantic") == "error_rate"
            and result.get("service") == service and isinstance(result.get("current"), (int, float))
            and result["current"] < 1 and (result.get("window_minutes") or 0) <= CONTRADICTION_MAX_WINDOW_MINUTES
        ):
            return None
    return f"The only cited observations are error rates for {service} below 1%."


def audit_hypothesis(hypothesis: dict | None, evidence: list[dict], retrieved_chunks: list[dict] | None = None) -> dict:
    kinds = classify_evidence(evidence, retrieved_chunks)
    by_id = {entry["evidence_id"]: entry for entry in evidence if entry.get("evidence_id")}
    items = {
        evidence_id: {
            "evidence_id": evidence_id,
            "kind": kinds[evidence_id],
            "tool": by_id.get(evidence_id, {}).get("tool"),
            "result": by_id.get(evidence_id, {}).get("result") or {},
            "anomalies": anomalies(by_id[evidence_id]) if kinds[evidence_id] == OBSERVED and evidence_id in by_id else [],
        }
        for evidence_id in kinds
    }

    claims, warnings = [], []
    for field in CLAIM_FIELDS:
        assertion = (hypothesis or {}).get(field)
        if not assertion:
            continue
        value = str(assertion.get("value", ""))
        references = assertion.get("evidence_references") or []
        unknown = [r.get("evidence_id") for r in references if r.get("evidence_id") not in items]
        if unknown:
            warnings.append(f"{field} cites evidence that does not exist in this investigation: {unknown}")
        cited = [
            items[r["evidence_id"]] for r in references
            if r.get("relationship") == "supports" and r.get("evidence_id") in items
        ]
        usable = [item for item in cited if item["kind"] in (OBSERVED, EMPTY, RUNBOOK)]
        observed = [item for item in cited if item["kind"] == OBSERVED]

        if not cited:
            verdict, reason = INSUFFICIENT, "No supporting evidence is cited."
        elif not usable:
            verdict, reason = INSUFFICIENT, "Every supporting reference is a failed or rejected call."
        elif not observed:
            verdict, reason = UNSUPPORTED, "Cited items are empty searches or runbook guidance, which observe nothing."
        elif any("recorded_text" in item["result"] for item in observed):
            verdict, reason = NEEDS_JUDGMENT, "Only a prose summary of this evidence was recorded."
        elif contradiction := _error_contradiction(value, cited):
            verdict, reason = CONTRADICTED, contradiction
        elif field in ("symptom_component", "root_cause_component", "affected_component"):
            verdict, reason = _component_verdict(field, value, observed)
        else:
            verdict, reason = NEEDS_JUDGMENT, "Whether this evidence establishes the statement needs judgement."

        claims.append({
            "field": field,
            "value": value,
            "verdict": verdict,
            "reason": reason,
            "evidence": [
                {
                    "evidence_id": r.get("evidence_id"),
                    "relationship": r.get("relationship"),
                    "kind": kinds.get(r.get("evidence_id"), "unknown"),
                }
                for r in references
            ],
        })

    first = next(
        (
            {"evidence_id": entry["evidence_id"], "detail": shown[0]["detail"], "service": shown[0]["service"]}
            for entry in evidence
            if kinds.get(entry.get("evidence_id")) == OBSERVED and (shown := anomalies(entry))
        ),
        None,
    )
    return {
        "contract_version": AUDIT_VERSION,
        "method": "deterministic",
        "claims": claims,
        "warnings": warnings,
        "failed_calls": [e for e, k in kinds.items() if k == FAILED],
        "rejected_calls": [e for e, k in kinds.items() if k == REJECTED],
        "empty_calls": [e for e, k in kinds.items() if k == EMPTY],
        "first_observed_anomaly": first,
    }
