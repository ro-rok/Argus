"""Did an evidence item actually observe anything?

A failed call, a rejected query, a search with no matches and a runbook section
can all be cited by ID, so structural grounding accepts them. None of them is
an observation of the incident, and none may support a causal claim on its own.
"""

from __future__ import annotations

OBSERVED = "observed"
FAILED = "failed"
REJECTED = "rejected"
EMPTY = "empty"
RUNBOOK = "runbook"


def classify_tool_evidence(entry: dict) -> str:
    status = entry.get("status")
    if status == "tool_query_contract_rejected":
        return REJECTED
    if status == "failed":
        return FAILED
    result = entry.get("result")
    if not isinstance(result, dict):
        return OBSERVED
    if result.get("error"):
        return FAILED
    tool = entry.get("tool")
    if tool == "search_logs" and result.get("match_count") == 0:
        return EMPTY
    if tool == "list_recent_deploys" and "deploys" in result and not result["deploys"]:
        return EMPTY
    if tool == "query_metrics" and "current" in result and result["current"] is None:
        return EMPTY
    if tool in ("compare_service", "compare_dependency") and result.get("status") == "unavailable":
        return EMPTY
    return OBSERVED


def classify_evidence(evidence: list[dict] | None, retrieved_chunks: list[dict] | None) -> dict[str, str]:
    """`evidence_id -> kind` for one investigation."""
    kinds = {chunk["evidence_id"]: RUNBOOK for chunk in retrieved_chunks or [] if chunk.get("evidence_id")}
    for entry in evidence or []:
        if entry.get("evidence_id"):
            kinds[entry["evidence_id"]] = classify_tool_evidence(entry)
    return kinds


#: Claims that may justify an automated action.
GATING_FIELDS = ("root_cause_component", "failure_mechanism")


def unobserved_claims(hypothesis: dict | None, kinds: dict[str, str], fields: tuple[str, ...] = GATING_FIELDS) -> list[str]:
    """Fields whose supporting references include no real observation."""
    if not hypothesis:
        return []
    missing = []
    for field in fields:
        assertion = hypothesis.get(field)
        if not assertion:
            continue
        supports = [
            ref.get("evidence_id")
            for ref in assertion.get("evidence_references") or []
            if ref.get("relationship") == "supports"
        ]
        if not any(kinds.get(evidence_id) == OBSERVED for evidence_id in supports):
            missing.append(field)
    return missing
