from datetime import datetime, timedelta

from app.domain.confidence import score_confidence
from app.domain.observation import EMPTY, FAILED, OBSERVED, REJECTED, RUNBOOK, classify_evidence, unobserved_claims
from app.providers.observability.logs.base import LogQueryResult, to_tool_result_dict
from app.providers.observability.logs.recent import select_log_entries

START = datetime(2026, 1, 1, 0, 0, 0)


def _records():
    """120 healthy dependency calls followed by 30 failing ones."""
    records = []
    for i in range(150):
        records.append({
            "timestamp": (START + timedelta(seconds=i)).strftime("%Y-%m-%dT%H:%M:%S"),
            "level": "INFO", "service": "checkout-service", "message": "dependency_call",
            "dependency": "payment-service", "status_code": "200" if i < 120 else "connection_error",
        })
    return records


def _search(query, limit=50):
    return select_log_entries(
        _records(), service="checkout-service", query=query, start_time=START,
        end_time=START + timedelta(minutes=10), limit=limit,
    )


def test_truncation_keeps_the_newest_matches_including_failures():
    entries, total, hints = _search("payment-service")
    assert (len(entries), total, hints) == (50, 150, {})
    assert sum("connection_error" in entry.message for entry in entries) == 30
    assert [e.timestamp for e in entries] == sorted(e.timestamp for e in entries)


def test_totals_and_truncation_are_reported_separately():
    entries, total, hints = _search("payment-service")
    result = to_tool_result_dict(LogQueryResult(
        service="checkout-service", query="payment-service", window_minutes=10, entries=entries,
        provider_source="structured", total_match_count=total, hints=hints,
    ))
    assert (result["match_count"], result["returned_count"], result["truncated"]) == (150, 50, True)


def test_a_miss_returns_the_vocabulary_of_the_window():
    entries, total, hints = _search("payment service timeout")
    assert (entries, total) == ((), 0)
    assert hints["message"] == ["dependency_call"]
    assert hints["status_code"] == ["200", "connection_error"]


def _evidence():
    return [
        {"tool": "query_metrics", "status": "failed", "result": {"error": "x"}, "evidence_id": "failed"},
        {"tool": "search_logs", "status": "tool_query_contract_rejected", "result": {}, "evidence_id": "rejected"},
        {"tool": "search_logs", "status": "ok", "result": {"match_count": 0}, "evidence_id": "empty"},
        {"tool": "query_metrics", "status": "ok", "result": {"current": 45.0}, "evidence_id": "observed"},
    ]


def test_evidence_kinds():
    kinds = classify_evidence(_evidence(), [{"evidence_id": "runbook"}])
    assert kinds == {"failed": FAILED, "rejected": REJECTED, "empty": EMPTY, "observed": OBSERVED, "runbook": RUNBOOK}


def test_only_an_observation_can_support_a_gating_claim():
    kinds = classify_evidence(_evidence(), [{"evidence_id": "runbook"}])

    def claim(evidence_id):
        return {"value": "v", "evidence_references": [{"evidence_id": evidence_id, "relationship": "supports"}]}

    for evidence_id in ("failed", "rejected", "empty", "runbook", "unknown"):
        hypothesis = {"root_cause_component": claim(evidence_id), "failure_mechanism": claim("observed")}
        assert unobserved_claims(hypothesis, kinds) == ["root_cause_component"], evidence_id


def test_confidence_gains_nothing_from_empty_or_rejected_calls():
    def state(evidence_id):
        reference = {"evidence_id": evidence_id, "relationship": "supports"}
        assertion = {"value": "v", "evidence_references": [reference]}
        return {
            "structured_causal_status": "ok",
            "structured_causal_hypothesis": {
                "affected_component": assertion, "failure_mechanism": assertion, "causal_consequence": assertion,
            },
            "evidence": _evidence(),
        }

    observed, _ = score_confidence(state("observed"))
    for evidence_id in ("failed", "rejected", "empty"):
        score, components = score_confidence(state(evidence_id))
        assert score < observed
        assert components["citation_coverage"] == 0.0
