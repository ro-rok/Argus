"""M8.8 Part B/C: offline tests for `chaos.real_incident.evidence_trace` --
bounded, scrubbed real-run traceability excerpts. No I/O, no live
infrastructure, synthetic fixtures only."""

from chaos.real_incident.evidence_trace import (
    build_causal_prompt_trace,
    build_evidence_trace,
    build_retrieved_context_trace,
)
from chaos.real_incident.schemas import MAX_EVIDENCE_RESULT_EXCERPT_CHARS, MAX_RETRIEVED_CONTEXT_EXCERPT_CHARS


def _search_logs_entry(**overrides) -> dict:
    entry = {
        "evidence_id": "incident:REAL-INC-001:tool:search_logs:obs-0",
        "tool": "search_logs",
        "tool_args": {"service": "checkout-service", "query": "5xx error"},
        "status": "ok",
        "result": {
            "provider_source": "structured",
            "log_lines": [],
            "match_count": 0,
            "query_provenance": {"raw_line_count": 168, "log_source": "/workspaces/Argus/testbed", "container": "checkout-service"},
        },
    }
    entry.update(overrides)
    return entry


def _query_metrics_entry(**overrides) -> dict:
    entry = {
        "evidence_id": "incident:REAL-INC-001:tool:query_metrics:obs-1",
        "tool": "query_metrics",
        "tool_args": {"service": "checkout-service", "metric": "error_rate"},
        "status": "ok",
        "result": {
            "provider_source": "prometheus",
            "current": 2.18,
            "query_provenance": {"promql": "sum(rate(...))", "prometheus_url": "http://localhost:9090"},
        },
    }
    entry.update(overrides)
    return entry


# ---------------------------------------------------------------------------
# Basic shape / evidence IDs, tool name, tool args, provider_source
# ---------------------------------------------------------------------------


def test_build_evidence_trace_captures_search_logs_evidence():
    entries = build_evidence_trace([_search_logs_entry()])
    assert len(entries) == 1
    entry = entries[0]
    assert entry.evidence_id == "incident:REAL-INC-001:tool:search_logs:obs-0"
    assert entry.tool == "search_logs"
    assert entry.tool_args == {"service": "checkout-service", "query": "5xx error"}
    assert entry.provider_source == "structured"
    assert entry.raw_line_count == 168
    assert entry.query_provenance_summary["container"] == "checkout-service"


def test_build_evidence_trace_captures_query_metrics_evidence():
    entries = build_evidence_trace([_query_metrics_entry()])
    assert entries[0].tool == "query_metrics"
    assert entries[0].provider_source == "prometheus"
    assert entries[0].raw_line_count is None  # query_metrics has no raw_line_count field


def test_build_evidence_trace_preserves_order_and_does_not_filter_or_reorder():
    """No re-matching / re-querying / reordering -- every entry given is
    represented, in the same order, regardless of tool/match_count."""
    entries_in = [_search_logs_entry(evidence_id="obs-0"), _query_metrics_entry(evidence_id="obs-1"), _search_logs_entry(evidence_id="obs-2")]
    entries_out = build_evidence_trace(entries_in)
    assert [e.evidence_id for e in entries_out] == ["obs-0", "obs-1", "obs-2"]


def test_build_evidence_trace_bounds_entry_count():
    from chaos.real_incident.schemas import MAX_EVIDENCE_TRACE_ENTRIES

    many = [_search_logs_entry(evidence_id=f"obs-{i}") for i in range(MAX_EVIDENCE_TRACE_ENTRIES + 5)]
    entries = build_evidence_trace(many)
    assert len(entries) == MAX_EVIDENCE_TRACE_ENTRIES


def test_build_evidence_trace_handles_failed_tool_call():
    entry = build_evidence_trace([{"evidence_id": "obs-0", "tool": "search_logs", "tool_args": {}, "status": "failed", "result": {"error": "boom"}}])[0]
    assert entry.status == "failed"
    assert "boom" in entry.result_excerpt


def test_build_evidence_trace_empty_list_returns_empty():
    assert build_evidence_trace([]) == []


# ---------------------------------------------------------------------------
# Deterministic truncation
# ---------------------------------------------------------------------------


def test_oversized_evidence_result_is_truncated_deterministically():
    huge_log_lines = ["x" * 500] * 20  # far larger than MAX_EVIDENCE_RESULT_EXCERPT_CHARS once JSON-dumped
    entry = build_evidence_trace([_search_logs_entry(result={"provider_source": "structured", "log_lines": huge_log_lines, "match_count": 20, "query_provenance": {}})])[0]
    assert entry.result_truncated is True
    assert len(entry.result_excerpt) == MAX_EVIDENCE_RESULT_EXCERPT_CHARS


def test_truncation_is_deterministic_same_input_same_output():
    huge_log_lines = ["y" * 500] * 20
    fixture = _search_logs_entry(result={"provider_source": "structured", "log_lines": huge_log_lines, "match_count": 20, "query_provenance": {}})
    first = build_evidence_trace([fixture])[0].result_excerpt
    second = build_evidence_trace([fixture])[0].result_excerpt
    assert first == second


def test_small_evidence_result_is_not_marked_truncated():
    entry = build_evidence_trace([_search_logs_entry()])[0]
    assert entry.result_truncated is False
    assert len(entry.result_excerpt) < MAX_EVIDENCE_RESULT_EXCERPT_CHARS


def test_retrieved_context_excerpt_is_truncated_deterministically():
    chunk = {"evidence_id": "retrieval:chunk-1", "section": "s", "score": 0.5, "text": "z" * 5000}
    entry = build_retrieved_context_trace([chunk])[0]
    assert entry.text_truncated is True
    assert len(entry.text_excerpt) == MAX_RETRIEVED_CONTEXT_EXCERPT_CHARS


def test_retrieved_context_trace_preserves_order_does_not_rescore():
    chunks = [
        {"evidence_id": "retrieval:c1", "section": "s1", "score": 0.5, "text": "a"},
        {"evidence_id": "retrieval:c2", "section": "s2", "score": 0.9, "text": "b"},
    ]
    entries = build_retrieved_context_trace(chunks)
    assert [e.evidence_id for e in entries] == ["retrieval:c1", "retrieval:c2"]
    assert [e.score for e in entries] == [0.5, 0.9]


def test_retrieved_context_trace_bounds_entry_count():
    from chaos.real_incident.schemas import MAX_RETRIEVED_CONTEXT_TRACE_ENTRIES

    many = [{"evidence_id": f"retrieval:c{i}", "section": "s", "score": 0.1, "text": "x"} for i in range(MAX_RETRIEVED_CONTEXT_TRACE_ENTRIES + 3)]
    entries = build_retrieved_context_trace(many)
    assert len(entries) == MAX_RETRIEVED_CONTEXT_TRACE_ENTRIES


# ---------------------------------------------------------------------------
# Secret / PII scrubbing
# ---------------------------------------------------------------------------


def test_mongodb_uri_is_scrubbed_from_evidence_excerpt():
    entry = build_evidence_trace([
        _search_logs_entry(result={"provider_source": "structured", "log_lines": ["mongodb+srv://user:pw@cluster0.example.mongodb.net/argus"], "match_count": 1, "query_provenance": {}})
    ])[0]
    assert "mongodb+srv://" not in entry.result_excerpt
    assert "cluster0.example.mongodb.net" not in entry.result_excerpt
    assert "[REDACTED]" in entry.result_excerpt


def test_redis_uri_is_scrubbed():
    entry = build_evidence_trace([
        _search_logs_entry(result={"provider_source": "structured", "log_lines": ["redis://default:secretpass@host:6379"], "match_count": 1, "query_provenance": {}})
    ])[0]
    assert "redis://" not in entry.result_excerpt
    assert "secretpass" not in entry.result_excerpt


def test_api_key_labeled_secret_is_scrubbed():
    entry = build_evidence_trace([
        _search_logs_entry(result={"provider_source": "structured", "log_lines": ["api_key: sk-abcdef1234567890"], "match_count": 1, "query_provenance": {}})
    ])[0]
    assert "sk-abcdef1234567890" not in entry.result_excerpt


def test_bearer_token_is_scrubbed():
    entry = build_evidence_trace([
        _search_logs_entry(result={"provider_source": "structured", "log_lines": ["Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.abc123"], "match_count": 1, "query_provenance": {}})
    ])[0]
    assert "eyJhbGciOiJIUzI1NiJ9" not in entry.result_excerpt


def test_scrubbing_applies_to_retrieved_context_text_too():
    chunk = {"evidence_id": "retrieval:c1", "section": "s", "score": 0.5, "text": "connection string: mongodb://user:pw@host/db"}
    entry = build_retrieved_context_trace([chunk])[0]
    assert "mongodb://" not in entry.text_excerpt


def test_scrubbing_applies_to_query_provenance_summary():
    entry = build_evidence_trace([
        _search_logs_entry(result={"provider_source": "structured", "log_lines": [], "match_count": 0, "query_provenance": {"note": "api_key=sk-shouldnotleak12345"}})
    ])[0]
    assert "sk-shouldnotleak12345" not in str(entry.query_provenance_summary)


def test_normal_evidence_content_is_not_over_scrubbed():
    """A sanity check that ordinary, non-secret content (service names,
    metric readings, deploy metadata) survives scrubbing unchanged."""
    entry = build_evidence_trace([_query_metrics_entry()])[0]
    assert "prometheus" in entry.result_excerpt
    assert "checkout-service" in str(entry.tool_args)


# ---------------------------------------------------------------------------
# Prompt hash/length capture without storing unsafe full prompts
# ---------------------------------------------------------------------------


def test_causal_prompt_trace_is_none_when_state_predates_the_field():
    assert build_causal_prompt_trace({}) is None
    assert build_causal_prompt_trace({"evidence": []}) is None


def test_causal_prompt_trace_captures_hash_and_length_for_both_versions():
    state = {
        "causal_prompt_trace": {
            "v2": {"schema_version": "ARGUS_STRUCTURED_CAUSAL_V2", "prompt_sha256": "a" * 64, "prompt_length_chars": 100, "prompt_length_bytes": 101},
            "v3": {"schema_version": "ARGUS_STRUCTURED_CAUSAL_V3", "prompt_sha256": "b" * 64, "prompt_length_chars": 200, "prompt_length_bytes": 202},
        }
    }
    trace = build_causal_prompt_trace(state)
    assert trace is not None
    assert trace.v2.prompt_sha256 == "a" * 64
    assert trace.v2.prompt_length_chars == 100
    assert trace.v3.prompt_sha256 == "b" * 64
    assert trace.v3.prompt_length_chars == 200


def test_causal_prompt_trace_model_has_no_field_for_the_raw_prompt_text():
    """Structural guarantee, not just a convention: the Pydantic model this
    builder returns has no field capable of holding a full prompt string."""
    from chaos.real_incident.schemas import CausalPromptTraceEntryModel

    assert set(CausalPromptTraceEntryModel.model_fields.keys()) == {
        "schema_version",
        "prompt_sha256",
        "prompt_length_chars",
        "prompt_length_bytes",
    }


def test_causal_prompt_trace_handles_partial_state_v2_only():
    state = {"causal_prompt_trace": {"v2": {"schema_version": "ARGUS_STRUCTURED_CAUSAL_V2", "prompt_sha256": "a" * 64, "prompt_length_chars": 1, "prompt_length_bytes": 1}}}
    trace = build_causal_prompt_trace(state)
    assert trace.v2 is not None
    assert trace.v3 is None
