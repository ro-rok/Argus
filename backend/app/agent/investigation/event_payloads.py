"""M10.0: bounded, presentation-safe payload projections and the runtime
emitter used to append `ARGUS_INVESTIGATION_EVENT_V1` events at real
investigation execution boundaries (node/tool/evidence). See
`app/domain/events.py` for the envelope contract and
`app/agent/investigation/graph.py`/`nodes.py` for the actual emission call
sites.

Every payload here is an INTENTIONAL, per-node/per-event-type bounded
projection -- never a raw `IncidentState` dump, never `messages` (LangChain
message objects, and the closest thing this codebase has to a chain-of-
thought carrier), never a full stack trace. `bound_json_value()` is the
generic string/list/depth truncator used inside those projections so an
unexpectedly large tool result or free-text field can never blow past the
bound even if a specific builder forgets to trim it explicitly.

Null-object emitter (byte-identical-by-default guarantee)
------------------------------------------------------------
`get_event_emitter()` returns `NULL_EVENT_EMITTER` (a no-op) unless the
caller's LangGraph `config["configurable"]` explicitly carries both
`event_repository` and `incident_id`. Every existing caller of
`graph.invoke()`/`graph.stream()` that does not set those two keys --
every pre-M10.0 test, and any future direct graph invocation that doesn't
opt in -- observes zero event-emission side effects and zero new I/O. This
is what makes M10.0 additive rather than a behavior change to the existing
graph.
"""

from __future__ import annotations

from typing import Any, Protocol

MAX_TEXT_CHARS = 500
MAX_FAILURE_REASON_CHARS = 200
MAX_LIST_ITEMS = 10
MAX_DEPTH = 3


def bound_text(text: Any, limit: int = MAX_TEXT_CHARS) -> str | None:
    if text is None:
        return None
    text = str(text)
    if len(text) <= limit:
        return text
    return text[:limit] + f"... [+{len(text) - limit} chars truncated]"


def bound_json_value(value: Any, *, max_str: int = MAX_TEXT_CHARS, max_list: int = MAX_LIST_ITEMS, max_depth: int = MAX_DEPTH, _depth: int = 0) -> Any:
    """Generic, defensive truncator for arbitrary tool-result/state-delta
    JSON-ish values -- strings are length-capped, lists/dicts are item-capped
    and depth-capped, primitives pass through unchanged. Never raises on
    unexpected shapes; falls back to a bounded `repr()`."""
    if _depth >= max_depth:
        return "[max depth reached]"
    if isinstance(value, str):
        return bound_text(value, max_str)
    if isinstance(value, bool) or value is None or isinstance(value, (int, float)):
        return value
    if isinstance(value, dict):
        items = list(value.items())[: max_list * 2]
        return {str(key): bound_json_value(val, max_str=max_str, max_list=max_list, max_depth=max_depth, _depth=_depth + 1) for key, val in items}
    if isinstance(value, (list, tuple)):
        bounded = [bound_json_value(item, max_str=max_str, max_list=max_list, max_depth=max_depth, _depth=_depth + 1) for item in list(value)[:max_list]]
        if len(value) > max_list:
            bounded.append(f"... [+{len(value) - max_list} more items truncated]")
        return bounded
    return bound_text(repr(value), max_str)


def _safe_failure_reason(error: BaseException) -> str:
    return bound_text(f"{type(error).__name__}: {error}", MAX_FAILURE_REASON_CHARS)


# ---------------------------------------------------------------------------
# Per-node node.completed summary builders. Each receives the pre-node state
# and the node's own returned state-delta dict; each returns a small,
# intentional, bounded dict -- never the raw delta. `default_node_summary`
# is the safe fallback for any node not explicitly covered here.
# ---------------------------------------------------------------------------


def _triage_summary(state: dict, result: dict) -> dict:
    entities = result.get("entities") or {}
    return {
        "severity": result.get("severity"),
        "alert_type": entities.get("alert_type"),
        "key_entities": bound_json_value(entities.get("key_entities", [])),
    }


def _retrieve_context_summary(state: dict, result: dict) -> dict:
    chunks = result.get("retrieved_chunks") or []
    return {"retrieved_count": len(chunks), "evidence_ids": [chunk.get("evidence_id") for chunk in chunks][:MAX_LIST_ITEMS]}


def _plan_investigation_summary(state: dict, result: dict) -> dict:
    return {"plan_excerpt": bound_text(result.get("investigation_plan", ""))}


def _gather_evidence_summary(state: dict, result: dict) -> dict:
    prior_count = len(state.get("evidence") or [])
    new_evidence = (result.get("evidence") or [])[prior_count:]
    return {
        "round": result.get("evidence_rounds", state.get("evidence_rounds", 0)),
        "new_evidence_count": len(new_evidence),
        "produced_evidence_ids": [entry.get("evidence_id") for entry in new_evidence],
    }


def _hypothesis_generator_summary(state: dict, result: dict) -> dict:
    return {
        "hypothesis_excerpt": bound_text(result.get("hypothesis", "")),
        "hypothesis_degraded": bool(result.get("hypothesis_degraded", False)),
        "structured_causal_status": result.get("structured_causal_status"),
        "structured_causal_status_v3": result.get("structured_causal_status_v3"),
        "grounding_errors_count": len(result.get("structured_causal_grounding_errors") or []),
        "grounding_errors_count_v3": len(result.get("structured_causal_grounding_errors_v3") or []),
    }


def _evidence_validator_summary(state: dict, result: dict) -> dict:
    return {
        "grounded": result.get("grounded"),
        "verification_sufficient": result.get("verification_sufficient"),
        "missing_evidence_count": len(result.get("missing_evidence") or []),
    }


def _confidence_scorer_summary(state: dict, result: dict) -> dict:
    return {"confidence": result.get("confidence")}


def _propose_action_summary(state: dict, result: dict) -> dict:
    proposed = result.get("proposed_action") or {}
    return {
        "action_required": result.get("action_required"),
        "action_type": proposed.get("type"),
        "escalation_reason": bound_text(result.get("escalation_reason") or "") or None,
    }


def _define_recovery_criteria_summary(state: dict, result: dict) -> dict:
    criteria = result.get("recovery_criteria") or {}
    return {
        "tool_name": criteria.get("tool_name"),
        "comparison": criteria.get("comparison"),
        "baseline_capture_failed": bool(criteria.get("baseline_capture_failed", False)),
    }


def _human_approval_summary(state: dict, result: dict) -> dict:
    return {"approval_decision": result.get("approval_decision"), "has_reason": bool(result.get("approval_reason"))}


def _execute_report_summary(state: dict, result: dict) -> dict:
    execution_result = result.get("execution_result") or {}
    return {"status": execution_result.get("status"), "detail_excerpt": bound_text(execution_result.get("detail", ""))}


def _verify_recovery_summary(state: dict, result: dict) -> dict:
    check = result.get("recovery_check_result") or {}
    return {"outcome": check.get("outcome"), "resolution_status": result.get("resolution_status"), "trust_level": result.get("trust_level")}


def _draft_postmortem_summary(state: dict, result: dict) -> dict:
    return {"postmortem_excerpt": bound_text(result.get("postmortem", ""))}


def _update_knowledge_base_summary(state: dict, result: dict) -> dict:
    return {"kb_doc_id": result.get("kb_doc_id") or None, "trusted": bool(result.get("kb_doc_id"))}


NODE_SUMMARY_BUILDERS = {
    "triage": _triage_summary,
    "retrieve_context": _retrieve_context_summary,
    "plan_investigation": _plan_investigation_summary,
    "gather_evidence": _gather_evidence_summary,
    "hypothesis_generator": _hypothesis_generator_summary,
    "evidence_validator": _evidence_validator_summary,
    "confidence_scorer": _confidence_scorer_summary,
    "propose_action": _propose_action_summary,
    "define_recovery_criteria": _define_recovery_criteria_summary,
    "human_approval": _human_approval_summary,
    "execute_report": _execute_report_summary,
    "verify_recovery": _verify_recovery_summary,
    "draft_postmortem": _draft_postmortem_summary,
    "update_knowledge_base": _update_knowledge_base_summary,
}


def default_node_summary(state: dict, result: dict) -> dict:
    return {"result_keys": bound_json_value(sorted(result.keys()))}


def build_node_completed_payload(node_name: str, state: dict, result: dict) -> dict:
    builder = NODE_SUMMARY_BUILDERS.get(node_name, default_node_summary)
    return builder(state, result)


class EventEmitterProtocol(Protocol):
    def emit_node_started(self, node_name: str, state: dict) -> None: ...
    def emit_node_completed(self, node_name: str, state: dict, result: dict) -> None: ...
    def emit_node_failed(self, node_name: str, error: BaseException) -> None: ...
    def emit_node_skipped(self, node_name: str, reason_code: str) -> None: ...
    def emit_tool_call_started(self, tool_name: str, args: dict, *, node_name: str = "gather_evidence") -> None: ...
    def emit_tool_call_completed(self, tool_name: str, args: dict, result: Any, evidence_id: str, *, node_name: str = "gather_evidence") -> None: ...
    def emit_tool_call_failed(self, tool_name: str, args: dict, error: BaseException, evidence_id: str, *, node_name: str = "gather_evidence") -> None: ...
    def emit_tool_call_rejected(self, tool_name: str, args: dict, contract_result: Any, evidence_id: str, *, node_name: str = "gather_evidence") -> None: ...
    def emit_evidence_recorded(
        self, evidence_id: str, evidence_kind: str, source_name: str, status: str, safe_summary: str | None, *, node_name: str = "gather_evidence"
    ) -> None: ...


class NullInvestigationEventEmitter:
    """No-op emitter -- see module docstring's byte-identical-by-default
    guarantee. Every method intentionally does nothing and returns `None`."""

    def emit_node_started(self, node_name: str, state: dict) -> None:
        return None

    def emit_node_completed(self, node_name: str, state: dict, result: dict) -> None:
        return None

    def emit_node_failed(self, node_name: str, error: BaseException) -> None:
        return None

    def emit_node_skipped(self, node_name: str, reason_code: str) -> None:
        return None

    def emit_tool_call_started(self, tool_name: str, args: dict, *, node_name: str = "gather_evidence") -> None:
        return None

    def emit_tool_call_completed(self, tool_name: str, args: dict, result: Any, evidence_id: str, *, node_name: str = "gather_evidence") -> None:
        return None

    def emit_tool_call_failed(self, tool_name: str, args: dict, error: BaseException, evidence_id: str, *, node_name: str = "gather_evidence") -> None:
        return None

    def emit_tool_call_rejected(self, tool_name: str, args: dict, contract_result: Any, evidence_id: str, *, node_name: str = "gather_evidence") -> None:
        return None

    def emit_evidence_recorded(
        self, evidence_id: str, evidence_kind: str, source_name: str, status: str, safe_summary: str | None, *, node_name: str = "gather_evidence"
    ) -> None:
        return None


NULL_EVENT_EMITTER = NullInvestigationEventEmitter()


class InvestigationEventEmitter:
    """Real emitter -- wraps a synchronous `InvestigationEventRepository`
    (`append_event_sync`, callable with no running event loop; see
    `app/repositories/investigation_events.py`). `producer` is fixed per
    event type, not per instance: "graph" for node.*, "tool-runtime" for
    tool.*/evidence.recorded -- see `app/domain/events.py`'s producer
    taxonomy note."""

    def __init__(self, repository, incident_id: str):
        self.repository = repository
        self.incident_id = incident_id

    def _append(self, event_type: str, producer: str, node_name: str | None, payload: dict) -> None:
        self.repository.append_event_sync(
            incident_id=self.incident_id,
            event_type=event_type,
            producer=producer,
            node_name=node_name,
            payload=payload,
        )

    def emit_node_started(self, node_name: str, state: dict) -> None:
        payload: dict[str, Any] = {}
        if node_name == "gather_evidence":
            payload["round"] = state.get("evidence_rounds", 0)
        self._append("node.started", "graph", node_name, payload)

    def emit_node_completed(self, node_name: str, state: dict, result: dict) -> None:
        payload = {"status": "completed", **build_node_completed_payload(node_name, state, result)}
        self._append("node.completed", "graph", node_name, payload)

    def emit_node_failed(self, node_name: str, error: BaseException) -> None:
        self._append("node.failed", "graph", node_name, {"safe_failure_reason": _safe_failure_reason(error)})

    def emit_node_skipped(self, node_name: str, reason_code: str) -> None:
        self._append("node.skipped", "graph", node_name, {"reason_code": reason_code})

    def emit_tool_call_started(self, tool_name: str, args: dict, *, node_name: str = "gather_evidence") -> None:
        payload = {"tool_name": tool_name, "safe_arguments": bound_json_value(args)}
        self._append("tool.call.started", "tool-runtime", node_name, payload)

    def emit_tool_call_completed(self, tool_name: str, args: dict, result: Any, evidence_id: str, *, node_name: str = "gather_evidence") -> None:
        payload: dict[str, Any] = {
            "tool_name": tool_name,
            "status": "ok",
            "safe_arguments": bound_json_value(args),
            "bounded_result_projection": bound_json_value(result),
            "evidence_id": evidence_id,
        }
        if isinstance(result, dict) and result.get("provider_source"):
            payload["provider_source"] = bound_text(result["provider_source"], 100)
        self._append("tool.call.completed", "tool-runtime", node_name, payload)

    def emit_tool_call_failed(self, tool_name: str, args: dict, error: BaseException, evidence_id: str, *, node_name: str = "gather_evidence") -> None:
        payload = {
            "tool_name": tool_name,
            "safe_arguments": bound_json_value(args),
            "safe_failure_reason": _safe_failure_reason(error),
            "evidence_id": evidence_id,
        }
        self._append("tool.call.failed", "tool-runtime", node_name, payload)

    def emit_tool_call_rejected(self, tool_name: str, args: dict, contract_result: Any, evidence_id: str, *, node_name: str = "gather_evidence") -> None:
        payload = {
            "tool_name": tool_name,
            "safe_arguments": bound_json_value(args),
            "contract_version": contract_result.contract_version,
            "violation_codes": bound_json_value(list(contract_result.violations)),
            "provider_invoked": False,
            "evidence_id": evidence_id,
        }
        self._append("tool.call.rejected", "tool-runtime", node_name, payload)

    def emit_evidence_recorded(
        self, evidence_id: str, evidence_kind: str, source_name: str, status: str, safe_summary: str | None, *, node_name: str = "gather_evidence"
    ) -> None:
        payload = {
            "evidence_id": evidence_id,
            "evidence_kind": evidence_kind,
            "source_name": source_name,
            "status": status,
            "safe_summary": bound_text(safe_summary) if safe_summary else None,
        }
        self._append("evidence.recorded", "tool-runtime", node_name, payload)


def get_event_emitter(config: dict | None) -> EventEmitterProtocol:
    if not config:
        return NULL_EVENT_EMITTER
    configurable = config.get("configurable") or {}
    repository = configurable.get("event_repository")
    incident_id = configurable.get("incident_id")
    if repository is None or not incident_id:
        return NULL_EVENT_EMITTER
    return InvestigationEventEmitter(repository, incident_id)
