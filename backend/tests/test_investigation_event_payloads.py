from app.agent.investigation.event_payloads import (
    NULL_EVENT_EMITTER,
    InvestigationEventEmitter,
    bound_json_value,
    bound_text,
    build_node_completed_payload,
    get_event_emitter,
)
from app.repositories.investigation_events import InMemoryInvestigationEventRepository


def test_bound_text_short_passthrough():
    assert bound_text("short") == "short"


def test_bound_text_truncates_long_strings():
    text = "x" * 1000
    bounded = bound_text(text, limit=100)
    assert bounded.startswith("x" * 100)
    assert "truncated" in bounded
    assert len(bounded) < len(text)


def test_bound_text_none_passthrough():
    assert bound_text(None) is None


def test_bound_json_value_truncates_long_list():
    bounded = bound_json_value(list(range(50)), max_list=5)
    assert bounded[:5] == [0, 1, 2, 3, 4]
    assert "more items truncated" in bounded[5]


def test_bound_json_value_bounds_nested_depth():
    nested = {"a": {"b": {"c": {"d": "too deep"}}}}
    bounded = bound_json_value(nested, max_depth=2)
    assert bounded["a"]["b"] == "[max depth reached]"


def test_bound_json_value_passes_through_primitives():
    assert bound_json_value(42) == 42
    assert bound_json_value(True) is True
    assert bound_json_value(None) is None
    assert bound_json_value(3.14) == 3.14


def test_bound_json_value_never_unbounded_for_large_dict():
    huge = {f"key{i}": "y" * 2000 for i in range(200)}
    bounded = bound_json_value(huge)
    assert all(len(str(v)) < 2000 for v in bounded.values())


# ---------------------------------------------------------------------------
# Node summary builders -- must never leak `messages` and must always be
# small, intentional projections.
# ---------------------------------------------------------------------------


def test_gather_evidence_summary_reports_only_newly_produced_evidence():
    state = {"evidence": [{"evidence_id": "incident:INC-1:tool:search_logs:obs-0"}], "evidence_rounds": 1}
    result = {
        "evidence": [
            {"evidence_id": "incident:INC-1:tool:search_logs:obs-0"},
            {"evidence_id": "incident:INC-1:tool:query_metrics:obs-1"},
        ],
        "evidence_rounds": 2,
        "messages": ["should never appear in the payload"],
    }
    payload = build_node_completed_payload("gather_evidence", state, result)
    assert payload["new_evidence_count"] == 1
    assert payload["produced_evidence_ids"] == ["incident:INC-1:tool:query_metrics:obs-1"]
    assert "messages" not in payload
    assert "evidence" not in payload


def test_hypothesis_generator_summary_excerpts_and_never_leaks_full_hypothesis():
    long_hypothesis = "root cause explanation " * 100
    result = {
        "hypothesis": long_hypothesis,
        "hypothesis_degraded": False,
        "structured_causal_status": "ok",
        "structured_causal_status_v3": "ok",
        "structured_causal_grounding_errors": [],
        "structured_causal_grounding_errors_v3": ["one error"],
    }
    payload = build_node_completed_payload("hypothesis_generator", {}, result)
    assert len(payload["hypothesis_excerpt"]) < len(long_hypothesis)
    assert payload["grounding_errors_count_v3"] == 1


def test_default_node_summary_used_for_unknown_node_name():
    payload = build_node_completed_payload("some_future_node", {}, {"a": 1, "b": 2})
    assert payload == {"result_keys": ["a", "b"]}


# ---------------------------------------------------------------------------
# Emitter wiring / null-object default
# ---------------------------------------------------------------------------


def test_get_event_emitter_returns_null_when_config_missing():
    assert get_event_emitter(None) is NULL_EVENT_EMITTER
    assert get_event_emitter({}) is NULL_EVENT_EMITTER
    assert get_event_emitter({"configurable": {}}) is NULL_EVENT_EMITTER
    assert get_event_emitter({"configurable": {"incident_id": "INC-1"}}) is NULL_EVENT_EMITTER


def test_get_event_emitter_returns_real_emitter_when_wired():
    repo = InMemoryInvestigationEventRepository()
    emitter = get_event_emitter({"configurable": {"incident_id": "INC-1", "event_repository": repo}})
    assert isinstance(emitter, InvestigationEventEmitter)


def test_null_emitter_all_methods_are_safe_no_ops():
    NULL_EVENT_EMITTER.emit_node_started("triage", {})
    NULL_EVENT_EMITTER.emit_node_completed("triage", {}, {})
    NULL_EVENT_EMITTER.emit_node_failed("triage", RuntimeError("boom"))
    NULL_EVENT_EMITTER.emit_node_skipped("human_approval", "reason")
    NULL_EVENT_EMITTER.emit_tool_call_started("search_logs", {})
    NULL_EVENT_EMITTER.emit_tool_call_completed("search_logs", {}, {}, "evidence-id")
    NULL_EVENT_EMITTER.emit_tool_call_failed("search_logs", {}, RuntimeError("boom"), "evidence-id")
    NULL_EVENT_EMITTER.emit_evidence_recorded("evidence-id", "tool", "search_logs", "ok", "summary")


def test_real_emitter_appends_bounded_node_events():
    repo = InMemoryInvestigationEventRepository()
    emitter = InvestigationEventEmitter(repo, "INC-1")
    emitter.emit_node_started("triage", {})
    emitter.emit_node_completed("triage", {}, {"severity": "P2", "entities": {"alert_type": "5xx_spike", "key_entities": ["checkout-service"]}})

    events = repo._events["INC-1"]
    assert [e.event_type for e in events] == ["node.started", "node.completed"]
    assert events[1].payload["severity"] == "P2"
    assert events[1].node_name == "triage"


def test_real_emitter_tool_call_failed_never_leaks_raw_exception_object():
    repo = InMemoryInvestigationEventRepository()
    emitter = InvestigationEventEmitter(repo, "INC-1")
    emitter.emit_tool_call_failed("query_metrics", {"service": "checkout-service"}, RuntimeError("connection refused"), "incident:INC-1:tool:query_metrics:obs-0")
    event = repo._events["INC-1"][0]
    assert event.event_type == "tool.call.failed"
    assert "RuntimeError" in event.payload["safe_failure_reason"]
    assert isinstance(event.payload["safe_failure_reason"], str)


def test_real_emitter_tool_call_rejected_marks_provider_not_invoked():
    class _FakeContractResult:
        contract_version = "ARGUS_TOOL_QUERY_CONTRACT_V2"
        violations = ["boolean_operator"]

    repo = InMemoryInvestigationEventRepository()
    emitter = InvestigationEventEmitter(repo, "INC-1")
    emitter.emit_tool_call_rejected("search_logs", {"query": "A OR B"}, _FakeContractResult(), "incident:INC-1:tool:search_logs:obs-0")
    event = repo._events["INC-1"][0]
    assert event.payload["provider_invoked"] is False
    assert event.payload["violation_codes"] == ["boolean_operator"]
