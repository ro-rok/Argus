"""M9.7: offline tests for `ARGUS_CAUSAL_GROUNDING_V3`
(`app.agent.investigation.semantic_grounding`) -- deterministic evidence-shape
guards, evidence-lookup normalization, and the orchestrator's aggregation
logic. Every test in this file monkeypatches `call_semantic_judge` (no live
LLM/provider call anywhere here); see test_semantic_grounding_judge.py for
the judge call's own offline-degradation tests and
test_semantic_grounding_real_inc_falsification.py for the (separately
marked) live-provider historical falsification tests."""

import pytest

from app.agent.investigation import semantic_grounding as sg
from app.agent.investigation.causal_schemas import CausalAssertion, EvidenceReference, StructuredCausalHypothesisV3
from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V2
from app.agent.investigation.semantic_judge import SemanticJudgeOutput

INCIDENT_ID = "INC-TEST-001"


def _tool_evidence(evidence_id: str, tool: str, status: str, result: dict) -> dict:
    return {"tool": tool, "args": {}, "result": result, "status": status, "evidence_id": evidence_id}


def _chunk_evidence(evidence_id: str, section: str, text: str) -> dict:
    doc_id = evidence_id.split(":", 1)[1]
    return {"doc_id": doc_id, "service": "checkout-service", "section": section, "text": text, "score": 0.9, "evidence_id": evidence_id}


def _assertion(value: str, *refs: tuple[str, str]) -> CausalAssertion:
    return CausalAssertion(
        value=value,
        evidence_references=[EvidenceReference(evidence_id=eid, relationship=rel, rationale="x") for eid, rel in refs],
    )


# Every field a test does not explicitly override cites this ID -- a failed
# tool call, resolved deterministically to `insufficient_evidence` with zero
# judge calls -- so a test that cares about exactly one field never needs to
# stub judge output for the other three required V3 fields.
BOILERPLATE_EVIDENCE_ID = f"incident:{INCIDENT_ID}:tool:query_metrics:obs-0"


def _boilerplate_evidence_entry() -> dict:
    return _tool_evidence(BOILERPLATE_EVIDENCE_ID, "query_metrics", "failed", {"error": "boilerplate default - not under test"})


def _hypothesis(**fields) -> StructuredCausalHypothesisV3:
    base = {
        "symptom_component": _assertion("checkout-service", (BOILERPLATE_EVIDENCE_ID, "supports")),
        "root_cause_component": _assertion("payment-service", (BOILERPLATE_EVIDENCE_ID, "supports")),
        "failure_mechanism": _assertion("timeout", (BOILERPLATE_EVIDENCE_ID, "supports")),
        "causal_consequence": _assertion("errors", (BOILERPLATE_EVIDENCE_ID, "supports")),
    }
    base.update(fields)
    return StructuredCausalHypothesisV3(**base)


# ---------------------------------------------------------------------------
# Phase C: apply_deterministic_guard
# ---------------------------------------------------------------------------


def test_guard_missing_evidence_record_is_not_assessable():
    status, reason = sg.apply_deterministic_guard(None)
    assert status == "not_assessable"
    assert reason == sg.REASON_EVIDENCE_CONTENT_UNAVAILABLE


def test_guard_failed_tool_call_is_insufficient_evidence():
    record = sg.EvidenceRecord(evidence_id="x", kind="tool", tool_name="query_metrics", status="failed", content={"error": "boom"})
    status, reason = sg.apply_deterministic_guard(record)
    assert status == "insufficient_evidence"
    assert reason == sg.REASON_TOOL_EXECUTION_FAILED


def test_guard_query_contract_rejected_is_insufficient_evidence():
    record = sg.EvidenceRecord(evidence_id="x", kind="tool", tool_name="search_logs", status="tool_query_contract_rejected", content={})
    status, reason = sg.apply_deterministic_guard(record)
    assert status == "insufficient_evidence"
    assert reason == sg.REASON_QUERY_REJECTED


def test_guard_zero_match_search_logs_is_unresolved_not_auto_rejected():
    """Critical: zero-match evidence must NOT be globally declared useless
    by structure alone -- it is left unresolved (status None) with an
    informational reason code, routed to the semantic judge so polarity
    against the assertion's own wording can be read."""
    record = sg.EvidenceRecord(evidence_id="x", kind="tool", tool_name="search_logs", status="ok", match_count=0, content={"match_count": 0})
    status, reason = sg.apply_deterministic_guard(record)
    assert status is None
    assert reason == sg.REASON_ZERO_MATCH_EVIDENCE


def test_guard_successful_non_zero_match_search_logs_is_unresolved():
    record = sg.EvidenceRecord(evidence_id="x", kind="tool", tool_name="search_logs", status="ok", match_count=3, content={"match_count": 3})
    status, reason = sg.apply_deterministic_guard(record)
    assert status is None
    assert reason is None


def test_guard_successful_metric_call_is_unresolved():
    record = sg.EvidenceRecord(evidence_id="x", kind="tool", tool_name="query_metrics", status="ok", content={"current": 1.3})
    status, reason = sg.apply_deterministic_guard(record)
    assert status is None
    assert reason is None


def test_guard_retrieval_evidence_is_unresolved():
    record = sg.EvidenceRecord(evidence_id="retrieval:c1", kind="retrieval", content={"text": "some runbook text"})
    status, reason = sg.apply_deterministic_guard(record)
    assert status is None
    assert reason is None


# ---------------------------------------------------------------------------
# build_evidence_lookup / evidence_payload_for_judge
# ---------------------------------------------------------------------------


def test_build_evidence_lookup_combines_tool_and_retrieval_evidence():
    evidence = [_tool_evidence("incident:INC:tool:search_logs:obs-0", "search_logs", "ok", {"match_count": 0, "log_lines": []})]
    chunks = [_chunk_evidence("retrieval:c1", "Dependency Graph", "checkout-service calls payment-service")]
    lookup = sg.build_evidence_lookup(evidence, chunks)
    assert set(lookup) == {"incident:INC:tool:search_logs:obs-0", "retrieval:c1"}
    assert lookup["incident:INC:tool:search_logs:obs-0"].kind == "tool"
    assert lookup["retrieval:c1"].kind == "retrieval"


def test_build_evidence_lookup_skips_entries_without_evidence_id():
    evidence = [{"tool": "search_logs", "args": {}, "result": {}, "status": "ok"}]
    lookup = sg.build_evidence_lookup(evidence, [])
    assert lookup == {}


def test_evidence_payload_for_judge_bounds_long_retrieval_text():
    long_text = "x" * (sg.MAX_JUDGE_TEXT_CHARS + 500)
    record = sg.EvidenceRecord(evidence_id="retrieval:c1", kind="retrieval", content={"section": "s", "text": long_text})
    payload = sg.evidence_payload_for_judge(record)
    assert len(payload["text"]) < len(long_text)
    assert "truncated" in payload["text"]


def test_evidence_payload_for_judge_never_includes_incident_or_ground_truth_keys():
    record = sg.EvidenceRecord(evidence_id="x", kind="tool", tool_name="query_metrics", status="ok", content={"current": 1.3, "unit": "ms"})
    payload = sg.evidence_payload_for_judge(record)
    forbidden = {"alert_text", "expected", "ground_truth", "expected_causal_labels", "hypothesis", "chaos_scenario"}
    assert forbidden.isdisjoint(payload.keys())


# ---------------------------------------------------------------------------
# Orchestrator: validate_semantic_grounding_v3
# ---------------------------------------------------------------------------


def _run(hypothesis, evidence, chunks, judge_output_by_field=None, judge_enabled=True, monkeypatch=None):
    def fake_judge(*, assertion_field, assertion_value, evidence_payload):
        if judge_output_by_field is None or assertion_field not in judge_output_by_field:
            raise AssertionError(f"judge should not have been called for {assertion_field!r}")
        return judge_output_by_field[assertion_field]

    monkeypatch.setattr(sg, "call_semantic_judge", fake_judge)
    full_evidence = [*evidence, _boilerplate_evidence_entry()] if not any(e["evidence_id"] == BOILERPLATE_EVIDENCE_ID for e in evidence) else evidence
    available_ids = {e["evidence_id"] for e in full_evidence} | {c["evidence_id"] for c in chunks}
    return sg.validate_semantic_grounding_v3(
        hypothesis, evidence=full_evidence, retrieved_chunks=chunks, incident_id=INCIDENT_ID, available_evidence_ids=available_ids,
        evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2, judge_enabled=judge_enabled,
    )


def test_structurally_invalid_field_is_not_assessable_and_never_calls_judge(monkeypatch):
    hypothesis = _hypothesis(failure_mechanism=CausalAssertion(value="timeout", evidence_references=[]))
    result = _run(hypothesis, [], [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field=None, monkeypatch=monkeypatch)
    mechanism = next(a for a in result.assertions if a.assertion_field == "failure_mechanism")
    assert mechanism.semantic_support_status == "not_assessable"
    assert mechanism.structural_validity is False
    assert sg.REASON_STRUCTURAL_GROUNDING_INVALID in mechanism.reason_codes


def test_all_supports_evidence_failed_tool_is_insufficient_evidence_no_judge_call(monkeypatch):
    hypothesis = _hypothesis(failure_mechanism=_assertion("payment dependency timeout", (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "supports")))
    evidence = [_tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "query_metrics", "failed", {"error": "no data"})]
    result = _run(hypothesis, evidence, [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field=None, monkeypatch=monkeypatch)
    mechanism = next(a for a in result.assertions if a.assertion_field == "failure_mechanism")
    assert mechanism.semantic_support_status == "insufficient_evidence"
    assert result.semantic_judge_calls == 0
    assert result.deterministic_guard_evaluations >= 1


def test_all_supports_evidence_query_rejected_is_insufficient_evidence(monkeypatch):
    hypothesis = _hypothesis(failure_mechanism=_assertion("payment dependency timeout", (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "supports")))
    evidence = [_tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "search_logs", "tool_query_contract_rejected", {"violations": ["boolean_operator_not_supported"]})]
    result = _run(hypothesis, evidence, [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field=None, monkeypatch=monkeypatch)
    mechanism = next(a for a in result.assertions if a.assertion_field == "failure_mechanism")
    assert mechanism.semantic_support_status == "insufficient_evidence"
    assert result.semantic_judge_calls == 0


def test_zero_match_evidence_judged_unsupported_for_affirmative_claim(monkeypatch):
    """Required test: a zero-match log search must not positively support an
    affirmative mechanism claim merely because the evidence ID is valid."""
    hypothesis = _hypothesis(failure_mechanism=_assertion("Cache Layer Failure / Thundering Herd", (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "supports")))
    evidence = [_tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "search_logs", "ok", {"match_count": 0, "log_lines": [], "query": "cache layer failure"})]
    judge_out = SemanticJudgeOutput(support_status="unsupported", unsupported_evidence_ids=[f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1"], reason="zero matches, no positive evidence of a cache failure")
    result = _run(hypothesis, evidence, [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field={"failure_mechanism": (judge_out, "gpt-5.5")}, monkeypatch=monkeypatch)
    mechanism = next(a for a in result.assertions if a.assertion_field == "failure_mechanism")
    assert mechanism.semantic_support_status == "unsupported"
    assert result.semantic_judge_calls == 1


def test_zero_match_evidence_judged_supported_for_explicit_negative_claim(monkeypatch):
    """Required test: zero-match evidence MAY support an explicitly negative
    assertion when semantically aligned."""
    hypothesis = _hypothesis(failure_mechanism=_assertion("No DB connection pool exhaustion errors were observed in logs", (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "supports")))
    evidence = [_tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "search_logs", "ok", {"match_count": 0, "log_lines": [], "query": "connection pool exhausted"})]
    judge_out = SemanticJudgeOutput(support_status="supported", supported_evidence_ids=[f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1"], reason="query targeted this exact failure mode and found nothing")
    result = _run(hypothesis, evidence, [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field={"failure_mechanism": (judge_out, "gpt-5.5")}, monkeypatch=monkeypatch)
    mechanism = next(a for a in result.assertions if a.assertion_field == "failure_mechanism")
    assert mechanism.semantic_support_status == "supported"
    assert f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1" in mechanism.supported_evidence_ids


def test_unrelated_deploy_evidence_does_not_support_payment_timeout_mechanism(monkeypatch):
    """Mirrors REAL-INC-001's actual finding: a real, successfully-returned
    deploy record about a different service/change than the claim."""
    hypothesis = _hypothesis(failure_mechanism=_assertion("Payment dependency timeout", (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-2", "supports")))
    evidence = [_tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-2", "list_recent_deploys", "ok", {"deploys": [{"commit_message": "promo-code lookup migrated to new cache layer"}]})]
    judge_out = SemanticJudgeOutput(support_status="unsupported", unsupported_evidence_ids=[f"incident:{INCIDENT_ID}:tool:query_metrics:obs-2"], reason="deploy is about checkout-service promo-code cache, unrelated to payment timeouts")
    result = _run(hypothesis, evidence, [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field={"failure_mechanism": (judge_out, "gpt-5.5")}, monkeypatch=monkeypatch)
    mechanism = next(a for a in result.assertions if a.assertion_field == "failure_mechanism")
    assert mechanism.semantic_support_status == "unsupported"


def test_direct_latency_metric_supports_latency_assertion(monkeypatch):
    hypothesis = _hypothesis(root_cause_component=_assertion("payment-service", (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-3", "supports")))
    evidence = [_tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-3", "query_metrics", "ok", {"metric": "response_time", "current": 1.36, "unit": "seconds"})]
    judge_out = SemanticJudgeOutput(support_status="supported", supported_evidence_ids=[f"incident:{INCIDENT_ID}:tool:query_metrics:obs-3"], reason="directly observed elevated payment-service response time")
    result = _run(hypothesis, evidence, [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field={"root_cause_component": (judge_out, "gpt-5.5")}, monkeypatch=monkeypatch)
    rc = next(a for a in result.assertions if a.assertion_field == "root_cause_component")
    assert rc.semantic_support_status == "supported"


def test_dependency_graph_context_supports_dependency_relationship(monkeypatch):
    hypothesis = _hypothesis(dependency_or_resource=_assertion("checkout-service's dependency on payment-service", ("retrieval:c1", "supports")))
    chunks = [_chunk_evidence("retrieval:c1", "Dependency Graph", "checkout-service -> payment-service (charge)")]
    judge_out = SemanticJudgeOutput(support_status="supported", supported_evidence_ids=["retrieval:c1"], reason="dependency graph explicitly states this relationship")
    result = _run(hypothesis, [], chunks, judge_output_by_field={"dependency_or_resource": (judge_out, "gpt-5.5")}, monkeypatch=monkeypatch)
    dep = next(a for a in result.assertions if a.assertion_field == "dependency_or_resource")
    assert dep.semantic_support_status == "supported"


def test_dependency_graph_context_alone_does_not_prove_runtime_failure(monkeypatch):
    hypothesis = _hypothesis(failure_mechanism=_assertion("payment-service dependency call failed at runtime", ("retrieval:c1", "supports")))
    chunks = [_chunk_evidence("retrieval:c1", "Dependency Graph", "checkout-service -> payment-service (charge)")]
    judge_out = SemanticJudgeOutput(support_status="unsupported", unsupported_evidence_ids=["retrieval:c1"], reason="static dependency graph, no runtime failure observation")
    result = _run(hypothesis, [], chunks, judge_output_by_field={"failure_mechanism": (judge_out, "gpt-5.5")}, monkeypatch=monkeypatch)
    mech = next(a for a in result.assertions if a.assertion_field == "failure_mechanism")
    assert mech.semantic_support_status == "unsupported"


def test_retrieved_runbook_mechanism_description_alone_does_not_prove_occurrence(monkeypatch):
    hypothesis = _hypothesis(failure_mechanism=_assertion("Payment dependency timeout", ("retrieval:c1", "supports")))
    chunks = [_chunk_evidence("retrieval:c1", "Payment Dependency Timeout Handling", "If payment-service is degraded, checkout-service should fail fast via its circuit breaker")]
    judge_out = SemanticJudgeOutput(support_status="unsupported", unsupported_evidence_ids=["retrieval:c1"], reason="describes a general possible mechanism, not a specific observation that it occurred")
    result = _run(hypothesis, [], chunks, judge_output_by_field={"failure_mechanism": (judge_out, "gpt-5.5")}, monkeypatch=monkeypatch)
    mech = next(a for a in result.assertions if a.assertion_field == "failure_mechanism")
    assert mech.semantic_support_status == "unsupported"


def test_one_supporting_one_irrelevant_evidence_id_yields_overall_supported_with_correct_breakdown(monkeypatch):
    hypothesis = _hypothesis(failure_mechanism=_assertion("Payment dependency timeout", (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "supports"), (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-2", "supports")))
    evidence = [
        _tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "query_metrics", "ok", {"metric": "response_time", "current": 1.4}),
        _tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-2", "list_recent_deploys", "ok", {"deploys": [{"commit_message": "unrelated promo-code cache change"}]}),
    ]
    judge_out = SemanticJudgeOutput(
        support_status="supported", supported_evidence_ids=[f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1"], unsupported_evidence_ids=[f"incident:{INCIDENT_ID}:tool:query_metrics:obs-2"],
        reason="t:1 directly measures elevated payment latency; t:2 is an unrelated deploy",
    )
    result = _run(hypothesis, evidence, [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field={"failure_mechanism": (judge_out, "gpt-5.5")}, monkeypatch=monkeypatch)
    mech = next(a for a in result.assertions if a.assertion_field == "failure_mechanism")
    assert mech.semantic_support_status == "supported"
    assert mech.supported_evidence_ids == [f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1"]
    assert mech.unsupported_evidence_ids == [f"incident:{INCIDENT_ID}:tool:query_metrics:obs-2"]


def test_contradiction_is_distinct_from_unsupported(monkeypatch):
    hypothesis = _hypothesis(failure_mechanism=_assertion("cache hit rate dropped to zero", (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "supports")))
    evidence = [_tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "query_metrics", "ok", {"metric": "cache_hit_rate", "current": 0.97})]
    judge_out = SemanticJudgeOutput(
        support_status="contradicted", contradicting_evidence_ids=[f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1"],
        reason="observed cache hit rate is 97%, directly inconsistent with the claimed drop to zero",
    )
    result = _run(hypothesis, evidence, [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field={"failure_mechanism": (judge_out, "gpt-5.5")}, monkeypatch=monkeypatch)
    mech = next(a for a in result.assertions if a.assertion_field == "failure_mechanism")
    assert mech.semantic_support_status == "contradicted"
    assert mech.semantic_support_status != "unsupported"


def test_model_declared_contradicts_reference_surfaces_without_a_judge_call(monkeypatch):
    """A model-declared `contradicts` reference on the SAME field is relayed
    deterministically into contradicting_evidence_ids -- it is structured
    metadata the model already produced, not a semantic judgment this
    module invents."""
    hypothesis = _hypothesis(
        failure_mechanism=_assertion("Payment dependency timeout", (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "supports"), (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-2", "contradicts")),
    )
    evidence = [
        _tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "list_recent_deploys", "ok", {"deploys": [{"commit_message": "unrelated"}]}),
        _tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-2", "search_logs", "ok", {"match_count": 5, "log_lines": ["circuit breaker held, no timeout observed"]}),
    ]
    judge_out = SemanticJudgeOutput(support_status="unsupported", unsupported_evidence_ids=[f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1"], reason="unrelated deploy")
    result = _run(hypothesis, evidence, [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field={"failure_mechanism": (judge_out, "gpt-5.5")}, monkeypatch=monkeypatch)
    mech = next(a for a in result.assertions if a.assertion_field == "failure_mechanism")
    assert f"incident:{INCIDENT_ID}:tool:query_metrics:obs-2" in mech.contradicting_evidence_ids
    assert mech.semantic_support_status == "contradicted"


def test_judge_disabled_leaves_unresolved_evidence_not_assessable(monkeypatch):
    hypothesis = _hypothesis(failure_mechanism=_assertion("Payment dependency timeout", (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "supports")))
    evidence = [_tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "query_metrics", "ok", {"metric": "response_time", "current": 1.4})]
    result = _run(hypothesis, evidence, [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field=None, judge_enabled=False, monkeypatch=monkeypatch)
    mech = next(a for a in result.assertions if a.assertion_field == "failure_mechanism")
    assert mech.semantic_support_status == "not_assessable"
    assert sg.REASON_SEMANTIC_JUDGE_DISABLED in mech.reason_codes
    assert result.semantic_judge_calls == 0


def test_judge_unavailable_degrades_to_not_assessable_never_supported(monkeypatch):
    hypothesis = _hypothesis(failure_mechanism=_assertion("Payment dependency timeout", (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "supports")))
    evidence = [_tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "query_metrics", "ok", {"metric": "response_time", "current": 1.4})]

    def failing_judge(**kwargs):
        return None, "judge_call_failed: boom"

    monkeypatch.setattr(sg, "call_semantic_judge", failing_judge)
    available_ids = {f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "retrieval:c1"}
    result = sg.validate_semantic_grounding_v3(
        hypothesis, evidence=evidence, retrieved_chunks=[_chunk_evidence("retrieval:c1", "s", "t")], incident_id=INCIDENT_ID,
        available_evidence_ids=available_ids, evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2, judge_enabled=True,
    )
    mech = next(a for a in result.assertions if a.assertion_field == "failure_mechanism")
    assert mech.semantic_support_status == "not_assessable"
    assert mech.semantic_support_status not in ("supported",)


def test_unpopulated_optional_field_is_skipped_entirely(monkeypatch):
    hypothesis = _hypothesis(dependency_or_resource=None)
    result = _run(hypothesis, [], [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field={
        "symptom_component": (SemanticJudgeOutput(support_status="supported", supported_evidence_ids=["retrieval:c1"], reason="x"), "gpt-5.5"),
        "root_cause_component": (SemanticJudgeOutput(support_status="supported", supported_evidence_ids=["retrieval:c1"], reason="x"), "gpt-5.5"),
        "failure_mechanism": (SemanticJudgeOutput(support_status="supported", supported_evidence_ids=["retrieval:c1"], reason="x"), "gpt-5.5"),
        "causal_consequence": (SemanticJudgeOutput(support_status="supported", supported_evidence_ids=["retrieval:c1"], reason="x"), "gpt-5.5"),
    }, monkeypatch=monkeypatch)
    fields = [a.assertion_field for a in result.assertions]
    assert "dependency_or_resource" not in fields


def test_aggregate_counters_and_judge_model_are_populated(monkeypatch):
    hypothesis = _hypothesis(failure_mechanism=_assertion("Payment dependency timeout", (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "supports"), (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-2", "supports")))
    evidence = [
        _tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "query_metrics", "failed", {"error": "no data"}),
        _tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-2", "query_metrics", "ok", {"metric": "response_time", "current": 1.4}),
    ]
    judge_out = SemanticJudgeOutput(support_status="supported", supported_evidence_ids=[f"incident:{INCIDENT_ID}:tool:query_metrics:obs-2"], reason="x")
    result = _run(hypothesis, evidence, [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field={"failure_mechanism": (judge_out, "gpt-5.5")}, monkeypatch=monkeypatch)
    # 1 from failure_mechanism's own failed t:1, plus 3 from the other required
    # fields' shared boilerplate (failed) citation -- see BOILERPLATE_EVIDENCE_ID.
    assert result.deterministic_guard_evaluations == 4
    assert result.semantic_judge_calls == 1
    assert result.semantic_judge_model == "gpt-5.5"
    assert result.any_primary_unsupported_or_contradicted is False


def test_any_primary_unsupported_flag_true_when_a_gating_field_fails(monkeypatch):
    hypothesis = _hypothesis(failure_mechanism=_assertion("Payment dependency timeout", (f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "supports")))
    evidence = [_tool_evidence(f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1", "list_recent_deploys", "ok", {"deploys": []})]
    judge_out = SemanticJudgeOutput(support_status="unsupported", unsupported_evidence_ids=[f"incident:{INCIDENT_ID}:tool:query_metrics:obs-1"], reason="unrelated")
    result = _run(hypothesis, evidence, [_chunk_evidence("retrieval:c1", "s", "t")], judge_output_by_field={"failure_mechanism": (judge_out, "gpt-5.5")}, monkeypatch=monkeypatch)
    assert result.any_primary_unsupported_or_contradicted is True
