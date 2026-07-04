import json
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.agent.investigation import nodes
from app.agent.investigation.graph import APPROVED_CONDITIONAL_EDGES, APPROVED_EDGES, APPROVED_NODES, graph
from app.agent.investigation.retrieval import POSTMORTEM_CHUNKS, retrieve_relevant_chunks_hybrid
from app.agent.investigation.schemas import EvidenceValidationResult, HypothesisResult, TriageResult
from app.agent.investigation.state import initial_state
from app.agent.investigation.tools import TOOLS_BY_NAME, reset_simulated_infra_state
from app.domain.confidence import score_confidence
from app.domain.recovery import resolve_recovery_threshold


def test_graph_structure_matches_m22_reference():
    graph_view = graph.get_graph()
    nodes_seen = set(graph_view.nodes) - {"__start__", "__end__"}
    edges_seen = {(edge.source, edge.target) for edge in graph_view.edges}
    expected_edges = set(APPROVED_EDGES)
    for source, targets in APPROVED_CONDITIONAL_EDGES.items():
        expected_edges.update((source, target) for target in targets.values())

    assert nodes_seen == set(APPROVED_NODES)
    assert len(nodes_seen) == 14
    assert edges_seen == expected_edges


def test_hybrid_retrieval_regression_hit_at_2_is_23_of_25():
    incidents = json.loads(Path("data/synthetic/incidents.json").read_text(encoding="utf-8"))
    correct = 0
    misses = []
    for incident in incidents:
        query = incident["alert_text"] + "\n" + "\n".join(incident["symptoms"])
        hits = retrieve_relevant_chunks_hybrid(query, service=incident["service"], k=2)
        hit_sections = [hit["section"] for hit in hits]
        if incident["relevant_runbook_section"] in hit_sections:
            correct += 1
        else:
            misses.append(incident["incident_id"])

    assert correct == 23
    assert misses == ["INC-001", "INC-021"]


def test_duplicate_tool_calls_are_skipped(monkeypatch):
    state = initial_state("alert", "checkout-service", ["symptom"])
    state["evidence"] = [{
        "tool": "search_logs",
        "args": {"service": "checkout-service", "query": "promo_code null cache", "minutes_back": 30},
        "result": {"match_count": 2},
        "status": "ok",
    }]
    state["messages"] = [SystemMessage(content="test"), HumanMessage(content="test")]
    state["evidence_rounds"] = 1

    monkeypatch.setattr(nodes.llm_client, "invoke_with_tools", lambda messages, tools: AIMessage(
        content="",
        tool_calls=[{
            "name": "search_logs",
            "args": {"service": "checkout-service", "query": "promo_code null cache", "minutes_back": 30},
            "id": "dup",
        }],
    ))

    out = nodes.gather_evidence_node(state)

    assert len(out["evidence"]) == 1
    assert any(isinstance(message, ToolMessage) and "Duplicate call skipped" in message.content for message in out["messages"])


def test_tool_failures_are_recorded_without_crashing(monkeypatch):
    state = initial_state("alert", "cart-service", ["symptom"])
    state["messages"] = [SystemMessage(content="test")]

    class BrokenTool:
        def invoke(self, args):
            raise RuntimeError("simulated Elasticsearch timeout")

    original_tool = TOOLS_BY_NAME["search_logs"]
    monkeypatch.setitem(TOOLS_BY_NAME, "search_logs", BrokenTool())
    monkeypatch.setattr(nodes.llm_client, "invoke_with_tools", lambda messages, tools: AIMessage(
        content="",
        tool_calls=[{
            "name": "search_logs",
            "args": {"service": "cart-service", "query": "redis pool exhausted", "minutes_back": 30},
            "id": "fail",
        }],
    ))

    out = nodes.gather_evidence_node(state)

    assert TOOLS_BY_NAME["search_logs"] is not original_tool
    assert out["evidence"][0]["status"] == "failed"
    assert "simulated Elasticsearch timeout" in out["evidence"][0]["result"]["error"]


def test_insufficient_evidence_escalates_and_remains_untrusted(monkeypatch):
    def fake_structured(schema, messages):
        if schema is TriageResult:
            return TriageResult(severity="P3", alert_type="ai_quality_regression", key_entities=["support-assistant-service"])
        if schema is HypothesisResult:
            return HypothesisResult(
                root_cause="Unable to resolve this AI-native incident with available generic tools; groundedness replay is required.",
                supporting_evidence=[],
            )
        if schema is EvidenceValidationResult:
            return EvidenceValidationResult(
                grounded=False,
                sufficient=False,
                supported_claims=[],
                contradicted_claims=[],
                missing_evidence=["groundedness replay required"],
                feedback="Cannot confirm without replaying retrieval and generation.",
            )
        raise AssertionError(schema)

    monkeypatch.setattr(nodes.llm_client, "invoke_structured", fake_structured)
    monkeypatch.setattr(nodes.llm_client, "invoke_with_tools", lambda messages, tools: AIMessage(content="", tool_calls=[]))
    monkeypatch.setattr(nodes.llm_client, "invoke", lambda messages: AIMessage(content="Fake unresolved postmortem."))

    incidents = json.loads(Path("data/synthetic/incidents.json").read_text(encoding="utf-8"))
    incident = next(item for item in incidents if item["incident_id"] == "INC-021")
    result = graph.invoke(
        initial_state(incident["alert_text"], incident["service"], incident["symptoms"]),
        {"configurable": {"thread_id": "test-insufficient-evidence"}},
    )

    assert result["execution_result"]["status"] == "escalated_insufficient_evidence"
    assert result["resolution_status"] == "unresolved"
    assert result["trust_level"] == "untrusted"
    assert result["kb_doc_id"] == ""


def test_confidence_is_bounded_and_exposes_tool_success_rate():
    confidence, components = score_confidence({
        "citations": ["search_logs"],
        "retrieved_chunks": [{"section": "runbook", "score": 0.9}],
        "evidence": [{"tool": "search_logs", "status": "ok"}],
        "supported_claims": ["claim"],
        "contradicted_claims": [],
        "missing_evidence": [],
    })

    assert 0.0 <= confidence <= 1.0
    assert "tool_success_rate" in components


def test_recovery_threshold_rejects_pre_action_already_satisfied_candidate():
    state = {
        "retrieved_chunks": [{"text": "5xx rate above threshold (12% over last 10 min)"}],
        "alert_text": "PagerDuty: checkout-service 5xx rate above threshold (12% over last 10 min)",
        "symptoms": ["5xx error rate jumped from ~0.3% to ~12%"],
    }

    resolved = resolve_recovery_threshold(state, "lte", 7.22)

    assert resolved["threshold"] == 0.3
    assert resolved["threshold_source"] == "incident_context"
    assert resolved["rejected_thresholds"] == [{
        "value": 12.0,
        "source": "runbook",
        "reason": "pre_action_baseline_already_satisfies_threshold",
    }]


def test_trusted_memory_write_only_for_trusted_statuses():
    base_state = {
        "service": "checkout-service",
        "hypothesis": "deploy regression",
        "postmortem": "Summary\nResolved.",
        "trust_level": "untrusted",
    }

    unresolved = nodes.update_knowledge_base_node({**base_state, "resolution_status": "unresolved"})
    assert unresolved["kb_doc_id"] == ""
    assert POSTMORTEM_CHUNKS == []

    trusted = nodes.update_knowledge_base_node({**base_state, "resolution_status": "verified_resolution", "trust_level": "high"})
    assert trusted["kb_doc_id"].startswith("postmortem-checkout-service-")
    assert len(POSTMORTEM_CHUNKS) == 1


def test_approval_resume_uses_same_thread(client):
    payload = {
        "incident_id": "INC-PARITY-APPROVE",
        "alert_text": "PagerDuty: checkout-service 5xx rate above threshold (12% over last 10 min)",
        "service": "checkout-service",
        "symptoms": ["5xx error rate on POST /checkout jumped from ~0.3% to ~12%"],
    }
    created = client.post("/alerts/ingest", json=payload).json()
    approved = client.post("/incidents/INC-PARITY-APPROVE/approve", json={"decision": "approved", "reason": "ok"}).json()

    assert approved["thread_id"] == created["thread_id"]
    assert approved["state"]["approval_decision"] == "approved"


def test_groq_rate_limit_retry_key_rotation_and_model_fallback(monkeypatch):
    from app.providers.llm import groq

    class FakeResponse:
        status_code = 429
        headers = {"retry-after": "0.01"}

    class RateLimitError(Exception):
        response = FakeResponse()

    class FakeCandidate:
        def __init__(self, model, key_slot):
            self.model = model
            self.key_slot = key_slot

        def invoke(self, messages):
            calls.append((self.model, self.key_slot))
            if self.model == groq.PRIMARY_MODEL:
                raise RateLimitError("status code: 429")
            return AIMessage(content="fallback success")

    calls = []
    groq.LLM_FAILOVER_EVENTS.clear()
    monkeypatch.setattr(groq, "get_configured_groq_keys", lambda: [("GROQ_API_KEY", "k1"), ("GROQ_API_KEY_2", "k2"), ("GROQ_API_KEY_3", "k3")])
    monkeypatch.setattr(groq.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(groq.GroqFailoverClient, "_build", lambda self, model, api_key: FakeCandidate(
        model,
        {"k1": "GROQ_API_KEY", "k2": "GROQ_API_KEY_2", "k3": "GROQ_API_KEY_3"}[api_key],
    ))

    result = groq.GroqFailoverClient().invoke("hello")

    assert result.content == "fallback success"
    assert calls[:4] == [
        (groq.PRIMARY_MODEL, "GROQ_API_KEY"),
        (groq.PRIMARY_MODEL, "GROQ_API_KEY"),
        (groq.PRIMARY_MODEL, "GROQ_API_KEY_2"),
        (groq.PRIMARY_MODEL, "GROQ_API_KEY_2"),
    ]
    assert calls[-1] == (groq.FALLBACK_MODEL, "GROQ_API_KEY")
    assert {"timestamp", "invocation_type", "model", "key_slot", "attempt", "outcome", "failure_type", "retry_after"} <= set(groq.LLM_FAILOVER_EVENTS[0])
    assert not any("k1" in str(event) or "hello" in str(event) or "fallback success" in str(event) for event in groq.LLM_FAILOVER_EVENTS)
