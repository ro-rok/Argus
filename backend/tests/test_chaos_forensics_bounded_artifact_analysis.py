"""M8.9 Phase E: offline tests for artifact-only bounded forensic analysis
(`evaluations.chaos.forensics.bounded_artifact_analysis`). No I/O, no
MongoDB, no live infrastructure -- synthetic fixtures shaped like the
bounded `evidence_trace`/`retrieved_context_trace` fields M8.8 added to
`RealIncidentRunArtifact`."""

from evaluations.chaos.forensics.bounded_artifact_analysis import (
    CONNECTION_FAILURE_KEYWORDS,
    TOOL_QUERY_CONTRACT_REJECTED_STATUS,
    agent_retry_observed,
    agent_retry_search_logs_calls_after_rejection,
    boolean_style_query_attempted,
    boolean_style_query_invoked,
    bounded_search_logs_keyword_hits,
    contract_rejection_events,
    contract_rejection_observed,
    detect_boolean_style_queries,
    first_retry_query_after_rejection,
    index_bounded_evidence_by_id,
    resolve_v3_supports_references,
    semantic_relevance_heuristic,
    timeout_first_appeared_in,
)


def _search_logs_trace_entry(**overrides) -> dict:
    entry = {
        "evidence_id": "incident:REAL-INC-002:tool:search_logs:obs-0",
        "tool": "search_logs",
        "tool_args": {"service": "checkout-service", "query": "5xx error"},
        "status": "ok",
        "provider_source": "structured",
        "result_excerpt": '{"log_lines": [], "match_count": 0}',
        "result_truncated": False,
    }
    entry.update(overrides)
    return entry


def _v3_hypothesis(**overrides) -> dict:
    hypothesis = {
        "symptom_component": {"value": "checkout-service", "evidence_references": [{"evidence_id": "obs-0", "relationship": "supports", "rationale": "r"}]},
        "root_cause_component": {"value": "payment-service", "evidence_references": [{"evidence_id": "obs-1", "relationship": "supports", "rationale": "r"}]},
        "failure_mechanism": {"value": "payment-service unavailable", "evidence_references": [{"evidence_id": "obs-1", "relationship": "supports", "rationale": "r"}]},
        "causal_consequence": {"value": "checkout error rate exceeded 20%", "evidence_references": [{"evidence_id": "obs-0", "relationship": "supports", "rationale": "r"}]},
    }
    hypothesis.update(overrides)
    return hypothesis


# ---------------------------------------------------------------------------
# search_logs bounded keyword search / boolean-query detection
# ---------------------------------------------------------------------------


def test_bounded_search_logs_keyword_hits_detects_zero_matches():
    hits = bounded_search_logs_keyword_hits([_search_logs_trace_entry()], CONNECTION_FAILURE_KEYWORDS)
    assert hits[0]["keyword_hit"] is False
    assert hits[0]["matched_keywords"] == []


def test_bounded_search_logs_keyword_hits_detects_a_real_hit():
    entry = _search_logs_trace_entry(result_excerpt='{"log_lines": ["status_code: connection_error"]}')
    hits = bounded_search_logs_keyword_hits([entry], CONNECTION_FAILURE_KEYWORDS)
    assert hits[0]["keyword_hit"] is True
    assert "connection_error" in hits[0]["matched_keywords"]


def test_bounded_search_logs_keyword_hits_ignores_non_search_logs_tools():
    entry = {"tool": "query_metrics", "result_excerpt": "connection_error"}
    assert bounded_search_logs_keyword_hits([entry], CONNECTION_FAILURE_KEYWORDS) == []


def test_bounded_search_logs_keyword_hits_ignores_the_echoed_query_text():
    """M8.10 regression: a query like "payment service unavailable" must
    never itself count as connection-failure evidence merely because the
    agent's own query text (echoed back into the result blob) contains
    "unavailable" -- only real, returned `log_lines` content counts. Exact
    shape observed in the real REAL-INC-003 artifact (obs-6): match_count=0,
    log_lines=[], yet the naive whole-blob substring search used to report
    a false "unavailable" hit purely from the echoed `query` field."""
    entry = _search_logs_trace_entry(
        tool_args={"service": "checkout-service", "query": "payment service unavailable", "minutes_back": 30},
        result_excerpt='{"log_lines": [], "match_count": 0, "provider_source": "structured", "query": "payment service unavailable", "service": "checkout-service", "window_minutes": 30}',
    )
    hits = bounded_search_logs_keyword_hits([entry], CONNECTION_FAILURE_KEYWORDS)
    assert hits[0]["keyword_hit"] is False
    assert hits[0]["matched_keywords"] == []


def test_bounded_search_logs_keyword_hits_still_detects_a_hit_inside_log_lines_alongside_a_matching_query():
    """The fix must not become a false negative either: a real hit inside
    `log_lines` is still detected even when the query text ALSO happens to
    contain a keyword."""
    entry = _search_logs_trace_entry(
        tool_args={"query": "connection refused"},
        result_excerpt='{"log_lines": ["ERROR payment-service: connection refused"], "match_count": 1, "query": "connection refused"}',
    )
    hits = bounded_search_logs_keyword_hits([entry], CONNECTION_FAILURE_KEYWORDS)
    assert hits[0]["keyword_hit"] is True
    assert "connection refused" in hits[0]["matched_keywords"]


def test_detect_boolean_style_queries_flags_or_phrasing():
    entry = _search_logs_trace_entry(tool_args={"service": "checkout-service", "query": "connection pool exhausted OR payment dependency timeout"})
    flagged = detect_boolean_style_queries([entry])
    assert len(flagged) == 1
    assert flagged[0]["evidence_id"] == entry["evidence_id"]


def test_detect_boolean_style_queries_does_not_flag_a_clean_single_term_query():
    entry = _search_logs_trace_entry(tool_args={"service": "checkout-service", "query": "connection_error"})
    assert detect_boolean_style_queries([entry]) == []


def test_detect_boolean_style_queries_flags_and_phrasing_too():
    entry = _search_logs_trace_entry(tool_args={"query": "payment-service AND unavailable"})
    flagged = detect_boolean_style_queries([entry])
    assert len(flagged) == 1


# ---------------------------------------------------------------------------
# timeout-first-appeared-in ordering
# ---------------------------------------------------------------------------


def test_timeout_first_appeared_in_retrieved_context():
    retrieved = [{"evidence_id": "retrieval:c1", "text_excerpt": "Payment Dependency Timeout Handling: fail fast via circuit breaker"}]
    evidence = [_search_logs_trace_entry()]
    assert timeout_first_appeared_in(retrieved, evidence, None) == "retrieved_context"


def test_timeout_first_appeared_in_evidence_when_absent_from_retrieved_context():
    retrieved = [{"evidence_id": "retrieval:c1", "text_excerpt": "unrelated runbook content"}]
    evidence = [_search_logs_trace_entry(result_excerpt='{"log_lines": ["operation timed out"]}')]
    assert timeout_first_appeared_in(retrieved, evidence, None) == "evidence"


def test_timeout_first_appeared_in_none_when_absent_everywhere():
    retrieved = [{"evidence_id": "retrieval:c1", "text_excerpt": "unrelated"}]
    evidence = [_search_logs_trace_entry()]
    hypothesis = _v3_hypothesis(failure_mechanism={"value": "payment-service unavailable, connection refused", "evidence_references": []})
    assert timeout_first_appeared_in(retrieved, evidence, hypothesis) is None


def test_timeout_first_appeared_in_structured_hypothesis_when_only_there():
    retrieved = [{"evidence_id": "retrieval:c1", "text_excerpt": "unrelated"}]
    evidence = [_search_logs_trace_entry()]
    hypothesis = _v3_hypothesis(failure_mechanism={"value": "generic timeout", "evidence_references": []})
    assert timeout_first_appeared_in(retrieved, evidence, hypothesis) == "structured_causal_hypothesis_v3"


# ---------------------------------------------------------------------------
# supports-reference resolution + semantic-relevance heuristic
# ---------------------------------------------------------------------------


def test_index_bounded_evidence_by_id_covers_both_tool_and_retrieval_entries():
    evidence = [{"evidence_id": "obs-0", "result_excerpt": "x"}]
    retrieved = [{"evidence_id": "retrieval:c1", "text_excerpt": "y"}]
    index = index_bounded_evidence_by_id(evidence, retrieved)
    assert index["obs-0"] == {"kind": "tool", "excerpt": "x"}
    assert index["retrieval:c1"] == {"kind": "retrieval", "excerpt": "y"}


def test_resolve_v3_supports_references_returns_excerpt_for_each_primary_field():
    hypothesis = _v3_hypothesis()
    evidence = [
        {"evidence_id": "obs-0", "result_excerpt": "checkout-service 5xx spike"},
        {"evidence_id": "obs-1", "result_excerpt": "payment-service connection_error"},
    ]
    resolved = resolve_v3_supports_references(hypothesis, evidence, [])
    assert resolved["root_cause_component"][0]["evidence_id"] == "obs-1"
    assert "connection_error" in resolved["root_cause_component"][0]["excerpt"]


def test_resolve_v3_supports_references_marks_unresolved_when_evidence_id_not_found():
    hypothesis = _v3_hypothesis()
    resolved = resolve_v3_supports_references(hypothesis, [], [])
    assert resolved["root_cause_component"][0]["kind"] == "unresolved"


def test_semantic_relevance_heuristic_true_when_keyword_overlaps():
    supports = [{"excerpt": "recent deploy of payment-service bumped PayFlow SDK"}]
    assert semantic_relevance_heuristic("payment-service", supports) is True


def test_semantic_relevance_heuristic_false_when_no_overlap():
    """Regression fixture matching the exact M8.7 REAL-INC-001 finding:
    failure_mechanism='Payment dependency timeout' cited a checkout-service
    promo-code-cache deploy -- structurally valid, semantically irrelevant."""
    supports = [{"excerpt": "checkout-service deploy: promo-code lookup migrated to new cache layer"}]
    assert semantic_relevance_heuristic("Payment dependency timeout", supports) is False


def test_semantic_relevance_heuristic_false_for_empty_value():
    assert semantic_relevance_heuristic("", [{"excerpt": "anything"}]) is False


# ---------------------------------------------------------------------------
# M8.10: tool-query-contract observability
# ---------------------------------------------------------------------------


def _rejected_trace_entry(**overrides) -> dict:
    entry = _search_logs_trace_entry(
        evidence_id="incident:REAL-INC-003:tool:search_logs:obs-0",
        tool_args={"service": "payment-service", "query": "connection refused OR unavailable", "minutes_back": 60},
        status=TOOL_QUERY_CONTRACT_REJECTED_STATUS,
        result_excerpt='{"status": "tool_query_contract_rejected", "violations": ["boolean_operator_not_supported"]}',
    )
    entry.update(overrides)
    return entry


def test_boolean_style_query_attempted_true_when_a_rejected_call_used_or_phrasing():
    assert boolean_style_query_attempted([_rejected_trace_entry()]) is True


def test_boolean_style_query_attempted_false_when_no_search_logs_calls():
    assert boolean_style_query_attempted([]) is False


def test_boolean_style_query_invoked_false_when_the_boolean_query_was_rejected_not_invoked():
    """The M8.10 success signal: a boolean-style query was attempted but,
    because it was rejected before provider invocation, never actually
    reached the provider."""
    assert boolean_style_query_invoked([_rejected_trace_entry()]) is False


def test_boolean_style_query_invoked_true_when_status_ok_pre_m8_10_regression_fixture():
    """Mirrors REAL-INC-002's actual (pre-M8.10) measured result: the
    boolean-style query was invoked against the provider (status == "ok")."""
    entry = _search_logs_trace_entry(tool_args={"query": "payment dependency failures OR circuit breaker activations"}, status="ok")
    assert boolean_style_query_invoked([entry]) is True


def test_boolean_style_query_invoked_false_for_a_clean_single_term_query():
    assert boolean_style_query_invoked([_search_logs_trace_entry(tool_args={"query": "connection_error"}, status="ok")]) is False


def test_contract_rejection_observed_true_when_a_rejection_is_present():
    assert contract_rejection_observed([_rejected_trace_entry()]) is True


def test_contract_rejection_observed_false_when_absent():
    assert contract_rejection_observed([_search_logs_trace_entry(status="ok")]) is False


def test_contract_rejection_events_reports_the_rejected_entry():
    events = contract_rejection_events([_rejected_trace_entry()])
    assert len(events) == 1
    assert events[0]["evidence_id"] == "incident:REAL-INC-003:tool:search_logs:obs-0"


def test_agent_retry_observed_true_when_a_search_logs_call_follows_the_rejection():
    rejected = _rejected_trace_entry()
    retry = _search_logs_trace_entry(evidence_id="incident:REAL-INC-003:tool:search_logs:obs-1", tool_args={"query": "connection refused"}, status="ok")
    assert agent_retry_observed([rejected, retry]) is True


def test_agent_retry_observed_false_when_no_rejection_ever_happened():
    ok_entry = _search_logs_trace_entry(status="ok")
    assert agent_retry_observed([ok_entry]) is False


def test_agent_retry_observed_false_when_rejection_is_the_last_entry():
    assert agent_retry_observed([_rejected_trace_entry()]) is False


def test_agent_retry_search_logs_calls_after_rejection_ignores_other_tools():
    rejected = _rejected_trace_entry()
    metrics_call = {"tool": "query_metrics", "evidence_id": "obs-1", "tool_args": {"metric": "latency"}, "status": "ok"}
    retry = _search_logs_trace_entry(evidence_id="obs-2", tool_args={"query": "connection refused"}, status="ok")
    retries = agent_retry_search_logs_calls_after_rejection([rejected, metrics_call, retry])
    assert len(retries) == 1
    assert retries[0]["query"] == "connection refused"


def test_first_retry_query_after_rejection_returns_the_first_literal_query():
    rejected = _rejected_trace_entry()
    retry1 = _search_logs_trace_entry(evidence_id="obs-1", tool_args={"query": "connection refused"}, status="ok")
    retry2 = _search_logs_trace_entry(evidence_id="obs-2", tool_args={"query": "unavailable"}, status="ok")
    assert first_retry_query_after_rejection([rejected, retry1, retry2]) == "connection refused"


def test_first_retry_query_after_rejection_none_when_no_retry():
    assert first_retry_query_after_rejection([_rejected_trace_entry()]) is None


def test_connection_failure_evidence_returned_after_a_successful_retry():
    """End-to-end forensic shape for the M8.10 expected-success case:
    reuses the existing (unmodified) bounded_search_logs_keyword_hits()."""
    rejected = _rejected_trace_entry()
    retry = _search_logs_trace_entry(
        evidence_id="obs-1",
        tool_args={"query": "connection refused"},
        status="ok",
        result_excerpt='{"log_lines": ["ERROR payment-service: connection refused"], "match_count": 1}',
    )
    hits = bounded_search_logs_keyword_hits([rejected, retry], CONNECTION_FAILURE_KEYWORDS)
    assert any(hit["keyword_hit"] for hit in hits)
