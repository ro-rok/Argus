"""M8.10 Phase G: offline tests for ARGUS_TOOL_QUERY_CONTRACT_V2
(`app.agent.investigation.tool_query_contract`) and its two LLM-facing
exposure points (the `search_logs` tool description and
`plan_investigation_node`'s SystemMessage). No LLM call, no I/O.
"""

from app.agent.investigation import nodes
from app.agent.investigation.state import initial_state
from app.agent.investigation.tool_query_contract import (
    SEARCH_LOGS_QUERY_CONTRACT_TEXT,
    TOOL_QUERY_CONTRACT_VERSION,
    VIOLATION_BOOLEAN_OPERATOR,
    VIOLATION_EMPTY_QUERY,
    VIOLATION_PARENTHESES,
    VIOLATION_QUERY_DSL,
    VIOLATION_REGEX_OR_PIPE,
    VIOLATION_WILDCARD,
    ToolQueryContractResult,
    build_contract_rejection_message,
    validate_tool_query_contract,
)
from app.agent.investigation.tools import TOOLS_BY_NAME

# ---------------------------------------------------------------------------
# 1. Contract exists and is versioned
# ---------------------------------------------------------------------------


def test_contract_version_is_v2_and_explicit():
    assert TOOL_QUERY_CONTRACT_VERSION == "ARGUS_TOOL_QUERY_CONTRACT_V2"


def test_validate_tool_query_contract_result_carries_contract_version():
    result = validate_tool_query_contract("search_logs", {"query": "connection refused"})
    assert result.contract_version == TOOL_QUERY_CONTRACT_VERSION


def test_tool_query_contract_result_is_a_typed_strict_model():
    result = validate_tool_query_contract("search_logs", {"query": "connection refused"})
    assert isinstance(result, ToolQueryContractResult)
    assert hasattr(result, "tool_name")
    assert hasattr(result, "valid")
    assert hasattr(result, "violations")
    assert hasattr(result, "normalized_metadata")


# ---------------------------------------------------------------------------
# 2. search_logs contract states case-insensitive literal substring
#    semantics, on BOTH LLM-facing exposure points
# ---------------------------------------------------------------------------


def test_contract_text_states_case_insensitive_literal_substring():
    assert "case-insensitive literal substring" in SEARCH_LOGS_QUERY_CONTRACT_TEXT


def test_search_logs_tool_description_states_case_insensitive_literal_substring():
    assert "case-insensitive literal substring" in TOOLS_BY_NAME["search_logs"].description


def test_plan_investigation_system_message_states_case_insensitive_literal_substring(monkeypatch):
    state = initial_state("PagerDuty: checkout-service 5xx spike", "checkout-service", ["5xx spike"])
    state["retrieved_chunks"] = []
    captured = {}

    class _Resp:
        content = "plan"

    def fake_invoke(messages):
        captured["messages"] = messages
        return _Resp()

    monkeypatch.setattr(nodes.llm_client, "invoke", fake_invoke)
    nodes.plan_investigation_node(state)

    system_messages = [m for m in captured["messages"] if type(m).__name__ == "SystemMessage"]
    assert any("case-insensitive literal substring" in m.content for m in system_messages)


def test_causal_hypothesis_prompt_builders_are_untouched_by_tool_contract_text():
    """The causal-diagnosis prompt builders are a completely separate
    prompt-construction path from the tool-use instructions above -- they
    must never mention the search_logs query contract."""
    v2_prompt = nodes.build_causal_hypothesis_prompt("base prompt", {"incident:X:tool:search_logs:obs-0"})
    v3_prompt = nodes.build_causal_hypothesis_prompt_v3("base prompt", {"incident:X:tool:search_logs:obs-0"})
    assert "ARGUS_TOOL_QUERY_CONTRACT_V2" not in v2_prompt
    assert "ARGUS_TOOL_QUERY_CONTRACT_V2" not in v3_prompt
    assert "case-insensitive literal substring" not in v2_prompt
    assert "case-insensitive literal substring" not in v3_prompt


# ---------------------------------------------------------------------------
# 3-8. Invalid query patterns, one per required violation category
# ---------------------------------------------------------------------------


def test_boolean_or_query_is_invalid():
    result = validate_tool_query_contract("search_logs", {"query": "connection refused OR unavailable"})
    assert result.valid is False
    assert VIOLATION_BOOLEAN_OPERATOR in result.violations


def test_boolean_and_query_is_invalid():
    result = validate_tool_query_contract("search_logs", {"query": "timeout AND payment"})
    assert result.valid is False
    assert VIOLATION_BOOLEAN_OPERATOR in result.violations


def test_regex_pipe_query_is_invalid():
    result = validate_tool_query_contract("search_logs", {"query": "error|refused"})
    assert result.valid is False
    assert VIOLATION_REGEX_OR_PIPE in result.violations


def test_parentheses_query_is_invalid():
    result = validate_tool_query_contract("search_logs", {"query": "(connection refused)"})
    assert result.valid is False
    assert VIOLATION_PARENTHESES in result.violations


def test_wildcard_query_is_invalid():
    result = validate_tool_query_contract("search_logs", {"query": "connection*"})
    assert result.valid is False
    assert VIOLATION_WILDCARD in result.violations


def test_query_dsl_field_value_syntax_is_invalid():
    result = validate_tool_query_contract("search_logs", {"query": "service:payment AND error"})
    assert result.valid is False
    assert VIOLATION_QUERY_DSL in result.violations
    assert VIOLATION_BOOLEAN_OPERATOR in result.violations


def test_empty_query_is_invalid():
    result = validate_tool_query_contract("search_logs", {"query": ""})
    assert result.valid is False
    assert VIOLATION_EMPTY_QUERY in result.violations


def test_whitespace_only_query_is_invalid():
    result = validate_tool_query_contract("search_logs", {"query": "   "})
    assert result.valid is False
    assert VIOLATION_EMPTY_QUERY in result.violations


def test_real_inc_002_actual_bad_query_is_invalid():
    """The exact boolean-style query text observed in REAL-INC-002's
    forensic report -- the concrete regression this milestone exists to
    fix."""
    result = validate_tool_query_contract(
        "search_logs",
        {"query": "payment dependency failures OR circuit breaker activations OR connection pool exhausted"},
    )
    assert result.valid is False
    assert VIOLATION_BOOLEAN_OPERATOR in result.violations


# ---------------------------------------------------------------------------
# 9. Valid single-literal queries pass, exactly the documented examples
# ---------------------------------------------------------------------------


VALID_QUERY_EXAMPLES = (
    "connection refused",
    "connection reset",
    "connection_error",
    "unavailable",
    "unreachable",
    "circuit breaker",
    "connection pool exhausted",
    "payment dependency failures",
)


def test_valid_literal_queries_pass():
    for query in VALID_QUERY_EXAMPLES:
        result = validate_tool_query_contract("search_logs", {"query": query})
        assert result.valid is True, f"expected {query!r} to be valid, got violations={result.violations}"
        assert result.violations == []


# ---------------------------------------------------------------------------
# Other tools are never constrained by this contract
# ---------------------------------------------------------------------------


def test_query_metrics_has_no_query_syntax_constraints():
    result = validate_tool_query_contract("query_metrics", {"service": "payment-service", "metric": "latency"})
    assert result.valid is True
    assert result.violations == []


def test_list_recent_deploys_has_no_query_syntax_constraints():
    result = validate_tool_query_contract("list_recent_deploys", {"service": "payment-service"})
    assert result.valid is True
    assert result.violations == []


def test_unknown_tool_name_defaults_to_valid_no_invented_constraints():
    result = validate_tool_query_contract("some_future_tool", {"anything": "at all (with) OR* pipes|"})
    assert result.valid is True
    assert result.violations == []


# ---------------------------------------------------------------------------
# 25-27. Boundary-aware boolean-operator detection
# ---------------------------------------------------------------------------


def test_coordinator_does_not_trigger_or_rejection():
    result = validate_tool_query_contract("search_logs", {"query": "coordinator unavailable"})
    assert result.valid is True
    assert VIOLATION_BOOLEAN_OPERATOR not in result.violations


def test_android_does_not_trigger_and_rejection():
    result = validate_tool_query_contract("search_logs", {"query": "android app crash"})
    assert result.valid is True
    assert VIOLATION_BOOLEAN_OPERATOR not in result.violations


def test_boundary_aware_detection_additional_substrings():
    for query in ("for example error", "grand total errors", "sandbox timeout", "world error"):
        result = validate_tool_query_contract("search_logs", {"query": query})
        assert VIOLATION_BOOLEAN_OPERATOR not in result.violations, f"{query!r} incorrectly flagged as boolean-style"


def test_standalone_or_at_string_boundaries_is_still_flagged():
    result = validate_tool_query_contract("search_logs", {"query": "OR nothing"})
    assert VIOLATION_BOOLEAN_OPERATOR in result.violations


# ---------------------------------------------------------------------------
# Rejection-message construction
# ---------------------------------------------------------------------------


def test_rejection_message_is_actionable_and_names_the_tool():
    result = validate_tool_query_contract("search_logs", {"query": "connection refused OR unavailable"})
    message = build_contract_rejection_message(result)
    assert "case-insensitive literal substring" in message
    assert "search_logs" in message
    assert "separate" in message.lower()
