"""M8.10 Phase G: offline tests proving ARGUS_TOOL_QUERY_CONTRACT_V2 is
enforced immediately before provider invocation inside
`gather_evidence_node`, mirroring `test_parity.py`'s existing
`test_duplicate_tool_calls_are_skipped`/`test_tool_failures_are_recorded_
without_crashing` mocking pattern (`monkeypatch.setattr(nodes.llm_client,
"invoke_with_tools", ...)` + `monkeypatch.setitem(TOOLS_BY_NAME, ...)`). No
LLM call, no I/O, no live testbed.
"""

import json

from langchain_core.messages import AIMessage, SystemMessage, ToolMessage

from app.agent.investigation import nodes
from app.agent.investigation.state import initial_state
from app.agent.investigation.tool_query_contract import TOOL_QUERY_CONTRACT_VERSION, VIOLATION_BOOLEAN_OPERATOR
from app.agent.investigation.tools import TOOLS_BY_NAME


class ExplodingTool:
    """A fake `search_logs` tool whose `.invoke` fails the test outright if
    ever called -- the strongest possible proof that an invalid query never
    reaches the provider."""

    def invoke(self, args):
        raise AssertionError(f"provider must not be invoked for a contract-invalid query, got args={args!r}")


class RecordingTool:
    def __init__(self, result):
        self.calls: list[dict] = []
        self._result = result

    def invoke(self, args):
        self.calls.append(args)
        return self._result


def _state(**overrides) -> dict:
    state = initial_state("PagerDuty: checkout-service 5xx spike", "checkout-service", ["5xx spike"], incident_id="INC-M8-10-TEST")
    state["messages"] = [SystemMessage(content="test")]
    state.update(overrides)
    return state


def _tool_call(name: str, args: dict, call_id: str) -> dict:
    return {"name": name, "args": args, "id": call_id}


# ---------------------------------------------------------------------------
# 10 & 11: invalid query rejected before, and provider never invoked
# ---------------------------------------------------------------------------


def test_boolean_or_query_is_rejected_before_provider_invocation(monkeypatch):
    state = _state()
    monkeypatch.setattr(
        nodes.llm_client,
        "invoke_with_tools",
        lambda messages, tools: AIMessage(
            content="",
            tool_calls=[_tool_call("search_logs", {"service": "checkout-service", "query": "connection refused OR unavailable", "minutes_back": 30}, "call1")],
        ),
    )
    monkeypatch.setitem(TOOLS_BY_NAME, "search_logs", ExplodingTool())

    out = nodes.gather_evidence_node(state)

    assert len(out["evidence"]) == 1
    entry = out["evidence"][0]
    assert entry["status"] == "tool_query_contract_rejected"
    assert entry["result"]["contract_version"] == TOOL_QUERY_CONTRACT_VERSION
    assert entry["result"]["tool_name"] == "search_logs"
    assert VIOLATION_BOOLEAN_OPERATOR in entry["result"]["violations"]


def test_real_inc_002_actual_query_text_is_rejected_before_provider_invocation(monkeypatch):
    """The exact query REAL-INC-002 sent to the provider and got zero
    matches from. Under M8.10 it must never reach the provider at all."""
    state = _state()
    bad_query = "payment dependency failures OR circuit breaker activations OR connection pool exhausted"
    monkeypatch.setattr(
        nodes.llm_client,
        "invoke_with_tools",
        lambda messages, tools: AIMessage(
            content="", tool_calls=[_tool_call("search_logs", {"service": "checkout-service", "query": bad_query, "minutes_back": 60}, "call1")]
        ),
    )
    monkeypatch.setitem(TOOLS_BY_NAME, "search_logs", ExplodingTool())

    out = nodes.gather_evidence_node(state)

    assert out["evidence"][0]["status"] == "tool_query_contract_rejected"


# ---------------------------------------------------------------------------
# A valid literal query invokes the provider normally
# ---------------------------------------------------------------------------


def test_valid_literal_query_invokes_provider_normally(monkeypatch):
    state = _state()
    fake_tool = RecordingTool({"match_count": 1, "log_lines": ["connection refused"], "provider_source": "structured"})
    monkeypatch.setattr(
        nodes.llm_client,
        "invoke_with_tools",
        lambda messages, tools: AIMessage(
            content="", tool_calls=[_tool_call("search_logs", {"service": "payment-service", "query": "connection refused", "minutes_back": 60}, "call1")]
        ),
    )
    monkeypatch.setitem(TOOLS_BY_NAME, "search_logs", fake_tool)

    out = nodes.gather_evidence_node(state)

    assert len(fake_tool.calls) == 1
    assert fake_tool.calls[0]["query"] == "connection refused"
    entry = out["evidence"][0]
    assert entry["status"] == "ok"
    assert entry["result"]["match_count"] == 1


def test_mixed_batch_only_rejects_the_invalid_call(monkeypatch):
    """One invalid search_logs call and one valid query_metrics call in the
    SAME LLM response -- only the invalid one is rejected."""
    state = _state()
    fake_metrics_tool = RecordingTool({"metric": "latency", "current": 3.0, "provider_source": "prometheus"})
    monkeypatch.setattr(
        nodes.llm_client,
        "invoke_with_tools",
        lambda messages, tools: AIMessage(
            content="",
            tool_calls=[
                _tool_call("search_logs", {"service": "checkout-service", "query": "timeout AND payment", "minutes_back": 30}, "call1"),
                _tool_call("query_metrics", {"service": "payment-service", "metric": "latency", "minutes_back": 30}, "call2"),
            ],
        ),
    )
    monkeypatch.setitem(TOOLS_BY_NAME, "search_logs", ExplodingTool())
    monkeypatch.setitem(TOOLS_BY_NAME, "query_metrics", fake_metrics_tool)

    out = nodes.gather_evidence_node(state)

    statuses = {entry["tool"]: entry["status"] for entry in out["evidence"]}
    assert statuses["search_logs"] == "tool_query_contract_rejected"
    assert statuses["query_metrics"] == "ok"
    assert len(fake_metrics_tool.calls) == 1


# ---------------------------------------------------------------------------
# 12: contract rejection recorded as evidence with a stable evidence ID
# ---------------------------------------------------------------------------


def test_contract_rejection_has_a_stable_evidence_id(monkeypatch):
    state = _state()
    monkeypatch.setattr(
        nodes.llm_client,
        "invoke_with_tools",
        lambda messages, tools: AIMessage(content="", tool_calls=[_tool_call("search_logs", {"service": "checkout-service", "query": "a OR b", "minutes_back": 30}, "call1")]),
    )
    monkeypatch.setitem(TOOLS_BY_NAME, "search_logs", ExplodingTool())

    out = nodes.gather_evidence_node(state)

    entry = out["evidence"][0]
    assert entry["evidence_id"] == "incident:INC-M8-10-TEST:tool:search_logs:obs-0"


def test_contract_rejection_result_carries_bounded_scrubbed_original_args_field(monkeypatch):
    state = _state()
    args = {"service": "checkout-service", "query": "a OR b", "minutes_back": 30}
    monkeypatch.setattr(nodes.llm_client, "invoke_with_tools", lambda messages, tools: AIMessage(content="", tool_calls=[_tool_call("search_logs", args, "call1")]))
    monkeypatch.setitem(TOOLS_BY_NAME, "search_logs", ExplodingTool())

    out = nodes.gather_evidence_node(state)

    assert out["evidence"][0]["result"]["bounded_scrubbed_original_args"] == args


# ---------------------------------------------------------------------------
# 13: ToolMessage gives actionable retry guidance
# ---------------------------------------------------------------------------


def test_tool_message_rejection_gives_actionable_retry_guidance(monkeypatch):
    state = _state()
    monkeypatch.setattr(
        nodes.llm_client,
        "invoke_with_tools",
        lambda messages, tools: AIMessage(content="", tool_calls=[_tool_call("search_logs", {"service": "checkout-service", "query": "connection refused OR unavailable", "minutes_back": 30}, "call1")]),
    )
    monkeypatch.setitem(TOOLS_BY_NAME, "search_logs", ExplodingTool())

    out = nodes.gather_evidence_node(state)

    tool_messages = [m for m in out["messages"] if isinstance(m, ToolMessage)]
    assert len(tool_messages) == 1
    payload = json.loads(tool_messages[0].content)
    assert payload["status"] == "tool_query_contract_rejected"
    assert "case-insensitive literal substring" in payload["message"]
    assert "search_logs" in payload["message"]


# ---------------------------------------------------------------------------
# 14: the existing evidence loop can continue after a contract rejection
# ---------------------------------------------------------------------------


def test_evidence_loop_continues_after_rejection_with_a_valid_retry(monkeypatch):
    state = _state()
    monkeypatch.setattr(
        nodes.llm_client,
        "invoke_with_tools",
        lambda messages, tools: AIMessage(content="", tool_calls=[_tool_call("search_logs", {"service": "payment-service", "query": "connection refused OR unavailable", "minutes_back": 30}, "call1")]),
    )
    monkeypatch.setitem(TOOLS_BY_NAME, "search_logs", ExplodingTool())

    round0 = nodes.gather_evidence_node(state)
    assert round0["evidence"][0]["status"] == "tool_query_contract_rejected"
    assert round0["evidence_rounds"] == 1

    # Simulate the graph looping back to gather_evidence for round 1 (see
    # routing.route_after_confidence), with the agent retrying using a
    # valid, single-literal query this time.
    next_state = _state(evidence=round0["evidence"], evidence_rounds=round0["evidence_rounds"], missing_evidence=["connection-failure evidence"])
    fake_tool = RecordingTool({"match_count": 2, "log_lines": ["connection refused"], "provider_source": "structured"})
    monkeypatch.setattr(
        nodes.llm_client,
        "invoke_with_tools",
        lambda messages, tools: AIMessage(content="", tool_calls=[_tool_call("search_logs", {"service": "payment-service", "query": "connection refused", "minutes_back": 30}, "call2")]),
    )
    monkeypatch.setitem(TOOLS_BY_NAME, "search_logs", fake_tool)

    round1 = nodes.gather_evidence_node(next_state)

    assert len(fake_tool.calls) == 1
    assert len(round1["evidence"]) == 2
    assert round1["evidence"][0]["status"] == "tool_query_contract_rejected"
    assert round1["evidence"][1]["status"] == "ok"
    assert round1["evidence"][1]["evidence_id"] == "incident:INC-M8-10-TEST:tool:search_logs:obs-1"


# ---------------------------------------------------------------------------
# 15: duplicate-call logic still works, including for a rejected call
# ---------------------------------------------------------------------------


def test_duplicate_of_a_previously_rejected_call_is_skipped_not_re_rejected(monkeypatch):
    args = {"service": "checkout-service", "query": "connection refused OR unavailable", "minutes_back": 30}
    state = _state()
    monkeypatch.setattr(nodes.llm_client, "invoke_with_tools", lambda messages, tools: AIMessage(content="", tool_calls=[_tool_call("search_logs", args, "call1")]))
    monkeypatch.setitem(TOOLS_BY_NAME, "search_logs", ExplodingTool())
    round0 = nodes.gather_evidence_node(state)

    next_state = _state(evidence=round0["evidence"], evidence_rounds=round0["evidence_rounds"])
    monkeypatch.setattr(nodes.llm_client, "invoke_with_tools", lambda messages, tools: AIMessage(content="", tool_calls=[_tool_call("search_logs", args, "call2")]))
    round1 = nodes.gather_evidence_node(next_state)

    assert len(round1["evidence"]) == 1  # no new evidence entry added
    duplicate_messages = [m for m in round1["messages"] if isinstance(m, ToolMessage) and "Duplicate call skipped" in m.content]
    assert len(duplicate_messages) == 1


def test_duplicate_valid_tool_calls_are_still_skipped(monkeypatch):
    """Regression guard: the pre-existing duplicate-call behavior for
    ordinary (contract-valid) calls, mirroring test_parity.py's
    test_duplicate_tool_calls_are_skipped, unaffected by the new contract
    validation step."""
    state = _state(evidence=[{
        "tool": "search_logs",
        "args": {"service": "checkout-service", "query": "promo_code null cache", "minutes_back": 30},
        "result": {"match_count": 2},
        "status": "ok",
    }], evidence_rounds=1)
    monkeypatch.setattr(
        nodes.llm_client,
        "invoke_with_tools",
        lambda messages, tools: AIMessage(content="", tool_calls=[_tool_call("search_logs", {"service": "checkout-service", "query": "promo_code null cache", "minutes_back": 30}, "dup")]),
    )

    out = nodes.gather_evidence_node(state)

    assert len(out["evidence"]) == 1
    assert any(isinstance(m, ToolMessage) and "Duplicate call skipped" in m.content for m in out["messages"])
