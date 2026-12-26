"""The dependency-aware, evidence-gated investigation (`ARGUS_GATED_V1`).

The graph is the same one. In `gated` mode its nodes:

1. compare every service and call edge in scope with its baseline, without a
   model;
2. let the model fill specific gaps with the usual tools;
3. ask for a diagnosis that is allowed to say it cannot tell;
4. check the causal chain deterministically and, if it is incomplete, look once
   more at what is missing;
5. end with a confirmed cause, a hypothesis labelled as one, or an abstention.

Only a confirmed cause can lead to a proposed action.
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agent.investigation.budget import BudgetExhausted, current_budget
from app.agent.investigation.causal_chain import (
    CONFIRMED,
    NO_FAULT,
    PLAUSIBLE,
    Observations,
    decide_outcome,
    named_service,
    narrative,
    verify_chain,
)
from app.agent.investigation.causal_schemas import CausalAssertion, EvidenceReference, NonEmptyText
from app.agent.investigation.telemetry_probe import COMPARISON_TOOLS
from app.domain.observation import EMPTY, FAILED, REJECTED, classify_tool_evidence
from app.providers.llm.routing import RateBudgetExceeded, SpendLimitReached

GATED_MODE = "gated"
BASELINE_MODE = "baseline"
GATED_VERSION = "ARGUS_GATED_V1"
GATED_SCHEMA_VERSION = "ARGUS_GATED_DIAGNOSIS_V1"
GATED_PROMPT_VERSION = "ARGUS_GATED_PROMPT_V1"

MAX_GATED_ROUNDS = 2
MAX_GATED_TOOL_CALLS = 20
MAX_MODEL_TOOL_CALLS_PER_ROUND = 3
MAX_GAP_QUERIES = 6
MAX_LOG_LINES = 6

_ASSERTION_FIELDS = (
    "symptom_component", "root_cause_component", "failure_mechanism", "dependency_or_resource", "causal_consequence",
)


class CitedAssertion(CausalAssertion):
    """A claim that cannot be given without saying what it rests on. Left
    optional, some models leave the references out altogether."""

    evidence_references: list[EvidenceReference] = Field(min_length=1, description="The observations this claim rests on.")


class GatedDiagnosis(BaseModel):
    """What the observations of one incident do and do not show."""

    model_config = ConfigDict(extra="forbid")

    assessment: Literal["cause_identified", "possible_cause", "cannot_determine", "no_fault_visible", "conflicting_evidence"] = Field(
        description=(
            "cause_identified: observations establish the whole chain. possible_cause: they fit but a link is "
            "missing. cannot_determine: the decisive data is absent. no_fault_visible: nothing departed from "
            "normal. conflicting_evidence: observations point different ways."
        )
    )
    symptom_component: CitedAssertion = Field(description="value is exactly one service name: the service that raised the alert or shows the symptoms.")
    root_cause_component: CitedAssertion | None = Field(
        default=None, description="value is exactly one service name and no other words: the service that failed. Omit when the observations do not show one."
    )
    mechanism_class: Literal["unavailable", "latency", "resource_saturation", "application_error", "change_related", "unknown"] = "unknown"
    failure_mechanism: CitedAssertion | None = Field(default=None, description="How it failed. Omit rather than guess.")
    dependency_or_resource: CitedAssertion | None = None
    causal_consequence: CitedAssertion | None = Field(default=None, description="What was observed to happen as a result.")
    alternative_hypotheses: list[CausalAssertion] = Field(default_factory=list)
    missing_evidence: list[NonEmptyText] = Field(default_factory=list, description="What would be needed to be sure.")
    recommended_observations: list[NonEmptyText] = Field(default_factory=list)


SYSTEM_PROMPT = (
    "You are Argus, an SRE investigation agent. Each service in scope and each call between services has already "
    "been compared with its own earlier behaviour. An alerting service is often not the one that failed: follow "
    "failing or slow calls to the service being called. You have three tools: query_metrics, search_logs and "
    "list_recent_deploys. Call one only to fill a specific gap, such as reading the errors on a degraded edge. "
    "Runbooks and deploys suggest possibilities; they are not observations of a failure. If nothing is missing, "
    "answer without calling a tool."
)


def is_gated(state) -> bool:
    return state.get("investigation_mode") == GATED_MODE


# ---- what the model is shown ------------------------------------------------


def _signals(signals: dict) -> str:
    parts = []
    for name, info in signals.items():
        label = name.replace("_", " ").replace(" ms", " (ms)").replace(" percent", " (% of limit)")
        if info["status"] == "unavailable":
            parts.append(f"{label}: no data ({info.get('reason', '')})")
        elif info["status"] == "degraded":
            parts.append(f"{label}: DEGRADED, baseline {info['baseline']:g}, now {info['observed']:g}, from {info['onset'][11:]}")
        else:
            parts.append(f"{label}: normal ({info['baseline']:g} to {info['observed']:g})")
    return "; ".join(parts)


def digest_line(entry: dict) -> str:
    result, args = entry["result"], entry["args"]
    target = args.get("service") if entry["tool"] == "compare_service" else f"{args.get('caller')} calling {args.get('dependency')}"
    text = f"- [{entry['evidence_id']}] {target}: "
    if result.get("status") == "unavailable":
        return text + f"NO DATA ({result.get('reason') or 'nothing recorded'})"
    if result.get("failure_kinds"):
        text += f"failures {json.dumps(result['failure_kinds'], sort_keys=True)}; "
    return text + _signals(result.get("signals", {}))


def format_observations(evidence: list[dict], max_lines: int = MAX_LOG_LINES) -> str:
    comparisons = [digest_line(e) for e in evidence if e["tool"] in COMPARISON_TOOLS]
    calls = []
    for entry in evidence:
        if entry["tool"] in COMPARISON_TOOLS:
            continue
        result = entry["result"]
        if isinstance(result, dict) and len(result.get("log_lines") or []) > max_lines:
            result = {**result, "log_lines": result["log_lines"][-max_lines:], "log_lines_not_shown": len(result["log_lines"]) - max_lines}
        kind = classify_tool_evidence(entry)
        mark = {FAILED: " [FAILED, nothing was observed]", REJECTED: " [REJECTED, never ran]", EMPTY: " [NO MATCHING DATA]"}.get(kind, "")
        calls.append(f"- [{entry['evidence_id']}] {entry['tool']}({json.dumps(entry['args'], sort_keys=True)}) -> {json.dumps(result)}{mark}")
    return (
        "Comparison with baseline (computed from the telemetry):\n" + ("\n".join(comparisons) or "(not available)")
        + "\n\nTool calls:\n" + ("\n".join(calls) or "(none)")
    )


def build_diagnosis_prompt(state, available_ids: set[str], runbook_text: str, runbook_label: str) -> str:
    previous = state.get("causal_chain")
    feedback = ""
    if previous and previous.get("missing_evidence"):
        feedback = "\nA check of your previous answer found these gaps:\n" + "\n".join(f"- {g}" for g in previous["missing_evidence"]) + "\n"
    return f"""Diagnose this incident from the observations.

Alert: {state['alert_text']}
Alerting service: {state['service']}

{format_observations(state['evidence'])}

{runbook_label}
{runbook_text}
{feedback}
Rules:
- The root cause is the furthest component along the failing calls that the observations show failing. Name the
  alerting service only when its own resource or behaviour is at fault and what it calls is healthy.
- A runbook, a deploy, a failed call or a search with no matches does not show that anything happened.
- One reading is not degradation; rely on the comparisons with baseline.
- A service that stopped answering may have no metrics of its own; the comparison of the calls to it is what
  shows it failing, so cite that line.
- If something needed is NO DATA, say so. Do not fill the gap with a likely story: leave the field out and
  choose cannot_determine or possible_cause.
- If nothing is DEGRADED, choose no_fault_visible and name no root cause.
- When you name a root cause, also give mechanism_class and failure_mechanism, as the observations show it:
  refused or unreachable calls are unavailable; timeouts or slow calls are latency; CPU at its limit is
  resource_saturation; error responses from a service whose own dependencies are healthy are application_error.
- cause_identified means the observations show which service failed and in what way. Why it failed internally need
  not be known; say that under missing_evidence. Use possible_cause only when the service or the way it failed is
  in doubt.
- In symptom_component and root_cause_component the value is one service name exactly as written above, with no
  other words.
- For every field you fill, cite at least one evidence id with relationship "supports". Use only the ids
  in square brackets above, exactly as written.

Allowed evidence ids:
{sorted(available_ids)}
"""


# ---- validating what the model returns --------------------------------------


def reference_errors(diagnosis: dict, available_ids: set[str]) -> list[str]:
    """An answer with unknown ids, or a claim with no supporting reference, is
    not accepted, whichever model produced it."""
    errors = []
    for field in _ASSERTION_FIELDS:
        assertion = diagnosis.get(field)
        if not assertion:
            continue
        references = assertion.get("evidence_references") or []
        unknown = [r["evidence_id"] for r in references if r["evidence_id"] not in available_ids]
        if unknown:
            errors.append(f"{field} cites ids that do not exist: {unknown}")
        if field in ("symptom_component", "root_cause_component") and named_service(assertion.get("value")) is None:
            errors.append(f"{field} must be exactly one service name")
        if field == "root_cause_component" and not any(
            r["relationship"] == "supports" and r["evidence_id"] in available_ids for r in references
        ):
            errors.append("root_cause_component has no supporting evidence reference")
    return errors


def cites_observation(diagnosis: dict | None, evidence: list[dict], field: str = "root_cause_component") -> bool:
    """Whether the model's own supporting references for `field` show its root
    cause failing. A runbook, an empty search or a healthy reading does not."""
    assertion = (diagnosis or {}).get(field) or {}
    root = named_service(((diagnosis or {}).get("root_cause_component") or {}).get("value"))
    cited = {r["evidence_id"] for r in assertion.get("evidence_references") or [] if r["relationship"] == "supports"}
    seen = Observations([e for e in evidence if e.get("evidence_id") in cited])
    return root is not None and seen.degraded(root)


def generate_diagnosis(prompt: str, available_ids: set[str], invoke) -> tuple[dict | None, list[str], str]:
    """`(diagnosis, errors, status)`. One retry with the errors named; a second
    bad answer keeps the text but is treated as unable to determine a cause."""
    errors: list[str] = []
    answer: dict | None = None
    for attempt in range(2):
        message = prompt if not attempt else f"{prompt}\n\nYour previous answer was rejected: {'; '.join(errors)}. Answer again."
        try:
            answer = invoke(GatedDiagnosis, message).model_dump(mode="json")
        except BudgetExhausted as error:
            return answer, [*errors, f"budget: {error}"], "budget_exhausted"
        except (SpendLimitReached, RateBudgetExceeded):
            raise
        except Exception as error:  # noqa: BLE001 - only a bad answer is retried
            # A provider or network failure is not an abstention by the model.
            if not (isinstance(error, (ValueError, AttributeError)) or "Invalid LLM request" in str(error)):
                raise
            errors = [f"no valid structured answer ({type(error).__name__})"]
            continue
        errors = reference_errors(answer, available_ids)
        if not errors:
            return answer, [], "ok"
    if answer is None:
        return None, errors, "generation_failed"
    return {**answer, "assessment": "cannot_determine"}, errors, "grounding_invalid"


def conclude(state, diagnosis: dict | None, errors: list[str], status: str) -> dict:
    """The node's state update: the chain check and the versioned outcome."""
    evidence = state.get("evidence", [])
    chain = verify_chain(diagnosis, evidence, state["service"])
    mechanism_cited = not (diagnosis or {}).get("failure_mechanism") or cites_observation(diagnosis, evidence, "failure_mechanism")
    outcome = decide_outcome(
        diagnosis or {"assessment": "cannot_determine"}, chain, cites_observation(diagnosis, evidence), mechanism_cited
    )
    budget = current_budget()
    outcome["stopped_because"] = budget.stopped_because if budget else None
    if errors:
        outcome["rejected_output"] = errors
    stored = None
    if diagnosis is not None:
        stored = {k: v for k, v in diagnosis.items() if v is not None}
        if "root_cause_component" in stored:
            stored["affected_component"] = stored["root_cause_component"]
    return {"diagnosis": stored, "chain": chain, "outcome": outcome, "status": status, "narrative": narrative(outcome)}


def gap_queries(chain: dict, evidence: list[dict]) -> list[tuple[str, dict]]:
    """Specific next observations for an incomplete chain."""
    queries: list[tuple[str, dict]] = []
    edges = [
        (e["result"]["service"], e["result"]["dependency"]) for e in evidence
        if e["tool"] == "compare_dependency" and e["result"].get("status") == "degraded"
    ]
    for caller, callee in edges[:3]:
        queries.append(("search_logs", {"service": caller, "query": callee, "minutes_back": 5}))
    root = chain.get("root_cause_component")
    for service in [*chain.get("points_further_to", []), *([root] if root else [chain.get("symptom_component")])]:
        queries.append(("search_logs", {"service": service, "query": "error", "minutes_back": 5}))
        queries.append(("list_recent_deploys", {"service": service, "hours_back": 6}))
    return queries


def should_look_again(state, outcome: dict) -> bool:
    """Only when there is something specific left that has not been asked."""
    budget = current_budget()
    if budget and budget.stopped_because:
        return False
    evidence = state.get("evidence", [])
    if (
        outcome["status"] in (CONFIRMED, NO_FAULT)
        or state.get("evidence_rounds", 0) >= MAX_GATED_ROUNDS
        or len(evidence) >= MAX_GATED_TOOL_CALLS
    ):
        return False
    asked = {(e["tool"], json.dumps(e["args"], sort_keys=True)) for e in evidence}
    return any(
        (name, json.dumps(args, sort_keys=True)) not in asked
        for name, args in gap_queries(state.get("causal_chain") or {}, evidence)
    )


def action_block_reason(state) -> str | None:
    outcome = state.get("diagnosis_outcome")
    if not outcome or outcome.get("remediation_allowed"):
        return None
    detail = next(iter(outcome.get("missing_evidence") or []), "")
    return f"{outcome['label']}: no automated action without a confirmed cause. {detail}".strip()


def postmortem(state) -> str:
    """Written from the outcome, so it cannot claim more than was established."""
    outcome = state["diagnosis_outcome"]
    lines = [f"Alert: {state['alert_text']}", f"Outcome: {outcome['label']}", state["hypothesis"], "", "Causal chain:"]
    lines += [f"- {link['link'].replace('_', ' ')}: {'established' if link['established'] else 'not established'}. {link['detail']}" for link in outcome["links"]]
    if outcome["missing_evidence"]:
        lines += ["", "Missing evidence:", *[f"- {item}" for item in outcome["missing_evidence"]]]
    if outcome["recommended_observations"]:
        lines += ["", "Recommended observations:", *[f"- {item}" for item in outcome["recommended_observations"]]]
    lines += ["", f"Action: {json.dumps(state.get('execution_result', {}))}"]
    return "\n".join(lines)
