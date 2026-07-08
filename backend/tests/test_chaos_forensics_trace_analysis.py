"""M8.7 offline tests: pure trace-analysis helpers used by the REAL-INC-001
forensic report. No I/O, no LLM call, synthetic fixtures only."""

from evaluations.chaos.forensics.trace_analysis import (
    causal_assertion_text,
    find_first_keyword_stage,
    index_evidence_by_id,
    search_logs_keyword_match_summary,
    supports_reference_evidence_ids,
)


def test_find_first_keyword_stage_returns_earliest_matching_stage_by_order():
    stages = [
        ("retrieved_context", "Payment Dependency Timeout Handling: fail fast via circuit breaker"),
        ("evidence", "no tool evidence mentions timeout"),
        ("hypothesis", "described as a timeout"),
    ]
    assert find_first_keyword_stage(stages, ("timeout",)) == "retrieved_context"


def test_find_first_keyword_stage_returns_none_when_absent():
    stages = [("retrieved_context", "unrelated text"), ("evidence", "also unrelated")]
    assert find_first_keyword_stage(stages, ("connection refused",)) is None


def test_find_first_keyword_stage_is_case_insensitive():
    stages = [("evidence", "Connection REFUSED while dialing payment-service")]
    assert find_first_keyword_stage(stages, ("connection refused",)) == "evidence"


def test_find_first_keyword_stage_matches_any_keyword_in_the_group():
    stages = [("evidence", "status_code: connection_error")]
    assert find_first_keyword_stage(stages, ("connection refused", "connection_error", "connection reset")) == "evidence"


def test_search_logs_keyword_match_summary_reports_zero_match_call_honestly():
    evidence = [
        {
            "tool": "search_logs",
            "tool_args": {"service": "checkout-service", "query": "connection pool exhausted OR payment dependency timeout"},
            "evidence_id": "incident:REAL-INC-001:tool:search_logs:obs-0",
            "result": {
                "log_lines": [],
                "match_count": 0,
                "provider_source": "structured",
                "query_provenance": {"raw_line_count": 168},
            },
        }
    ]
    summary = search_logs_keyword_match_summary(evidence, (("connection refused", "connection_error"),))
    assert len(summary) == 1
    entry = summary[0]
    assert entry["match_count"] == 0
    assert entry["raw_line_count"] == 168
    assert entry["keyword_hit_in_returned_lines"] is False
    assert entry["matched_keywords"] == []


def test_search_logs_keyword_match_summary_detects_a_real_hit_when_present():
    evidence = [
        {
            "tool": "search_logs",
            "tool_args": {"service": "checkout-service", "query": "connection_error"},
            "evidence_id": "obs-1",
            "result": {
                "log_lines": ['INFO checkout-service: dependency_call {"status_code": "connection_error"}'],
                "match_count": 1,
                "provider_source": "structured",
                "query_provenance": {"raw_line_count": 168},
            },
        }
    ]
    summary = search_logs_keyword_match_summary(evidence, (("connection_error",),))
    assert summary[0]["keyword_hit_in_returned_lines"] is True
    assert summary[0]["matched_keywords"] == ["connection_error"]


def test_search_logs_keyword_match_summary_ignores_non_search_logs_entries():
    evidence = [{"tool": "query_metrics", "result": {}}]
    assert search_logs_keyword_match_summary(evidence, (("timeout",),)) == []


def test_causal_assertion_text_extracts_value():
    hypothesis = {"affected_component": {"value": "checkout-service", "evidence_references": []}}
    assert causal_assertion_text(hypothesis, "affected_component") == "checkout-service"


def test_causal_assertion_text_handles_missing_field_and_none_hypothesis():
    assert causal_assertion_text(None, "affected_component") == ""
    assert causal_assertion_text({}, "affected_component") == ""
    assert causal_assertion_text({"affected_component": None}, "affected_component") == ""


def test_supports_reference_evidence_ids_filters_by_relationship():
    hypothesis = {
        "failure_mechanism": {
            "value": "Payment dependency timeout",
            "evidence_references": [
                {"evidence_id": "obs-0", "relationship": "context", "rationale": "no matches found"},
                {"evidence_id": "obs-2", "relationship": "supports", "rationale": "unrelated deploy"},
            ],
        }
    }
    assert supports_reference_evidence_ids(hypothesis, "failure_mechanism") == ["obs-2"]


def test_supports_reference_evidence_ids_empty_when_field_absent():
    assert supports_reference_evidence_ids({}, "dependency_or_resource") == []


def test_index_evidence_by_id_builds_lookup():
    evidence = [{"evidence_id": "obs-0", "tool": "search_logs"}, {"evidence_id": "obs-2", "tool": "list_recent_deploys"}]
    index = index_evidence_by_id(evidence)
    assert index["obs-0"]["tool"] == "search_logs"
    assert index["obs-2"]["tool"] == "list_recent_deploys"
    assert len(index) == 2


def test_index_evidence_by_id_skips_entries_without_evidence_id():
    evidence = [{"tool": "search_logs"}, {"evidence_id": "obs-1", "tool": "query_metrics"}]
    assert list(index_evidence_by_id(evidence).keys()) == ["obs-1"]
