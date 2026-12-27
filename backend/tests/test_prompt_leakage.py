"""No chaos scenario's answer may appear in text the model is given.

The V3 prompt example and V3 schema descriptions both did. They are kept for
history, and double as the positive control here: if the detector stops
flagging them, it has stopped working.
"""

import json
import re
from pathlib import Path

from app.agent.investigation import nodes, retrieval_router
from app.agent.investigation.causal_prompt_v4 import StructuredCausalHypothesisV4, build_causal_hypothesis_prompt_v4
from app.agent.investigation.causal_schemas import StructuredCausalHypothesis, StructuredCausalHypothesisV3
from app.agent.investigation.schemas import ActionDecision, EvidenceValidationResult, HypothesisResult, RecoveryCriteria, TriageResult
from app.agent.investigation.state import initial_state
from app.agent.investigation.tools import TOOLS
from chaos.registry import load_all_scenarios

REPO_ROOT = Path(__file__).resolve().parents[2]
NGRAM = 6


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _ground_truth_ngrams() -> set[tuple[str, ...]]:
    grams = set()
    for scenario in load_all_scenarios().values():
        for value in scenario.ground_truth_causal_dimensions.model_dump().values():
            words = _words(str(value or ""))
            grams.update(tuple(words[i:i + NGRAM]) for i in range(len(words) - NGRAM + 1))
    return grams


def _scenario_services() -> set[str]:
    return {s for sc in load_all_scenarios().values() for s in (sc.target_service, sc.observed_alert_service)}


def leaks(text: str) -> list[str]:
    words = _words(text)
    present = {tuple(words[i:i + NGRAM]) for i in range(len(words) - NGRAM + 1)}
    found = [" ".join(gram) for gram in sorted(present & _ground_truth_ngrams())]
    found += sorted(service for service in _scenario_services() if service in text)
    return found


def test_detector_flags_the_historical_v3_leaks():
    v3_prompt = nodes.build_causal_hypothesis_prompt_v3("alert", {"e1"})
    v3_schema = json.dumps(StructuredCausalHypothesisV3.model_json_schema())
    assert "payment-service" in leaks(v3_prompt)
    assert any("synchronous http dependency" in item for item in leaks(v3_schema))


def test_current_prompts_and_schemas_contain_no_answer():
    texts = {
        "v4 prompt": build_causal_hypothesis_prompt_v4("alert", {"e1"}),
        "v2 prompt": nodes.build_causal_hypothesis_prompt("alert", {"e1"}),
    }
    for schema in (
        StructuredCausalHypothesisV4, StructuredCausalHypothesis, TriageResult, HypothesisResult,
        EvidenceValidationResult, ActionDecision, RecoveryCriteria,
    ):
        texts[schema.__name__] = json.dumps(schema.model_json_schema())
    for tool in TOOLS:
        texts[tool.name] = tool.description + json.dumps(tool.args)
    for name, text in texts.items():
        assert leaks(text) == [], name


def test_a_full_investigation_sends_no_answer_to_the_model(monkeypatch):
    """Captures every prompt and schema of a run about an unrelated service."""
    seen: list[str] = []
    fake_invoke, fake_tools, fake_structured = (
        nodes.llm_client.invoke, nodes.llm_client.invoke_with_tools, nodes.llm_client.invoke_structured
    )

    def invoke(messages):
        seen.append(str(messages))
        return fake_invoke(messages)

    def with_tools(messages, tools):
        seen.append(str([m.content for m in messages]))
        seen.extend(tool.description for tool in tools)
        return fake_tools(messages=messages, tools=tools)

    def structured(schema, messages):
        seen.append(str(messages))
        if issubclass(schema, StructuredCausalHypothesisV3):
            seen.append(json.dumps(schema.model_json_schema()))
        return fake_structured(schema=schema, messages=messages)

    monkeypatch.setattr(nodes.llm_client, "invoke", invoke)
    monkeypatch.setattr(nodes.llm_client, "invoke_with_tools", with_tools)
    monkeypatch.setattr(nodes.llm_client, "invoke_structured", structured)
    # Retrieved knowledge is checked separately below.
    monkeypatch.setattr(nodes, "retrieve_context_chunks", lambda *a, **k: [])

    from app.agent.investigation.graph import graph

    graph.invoke(
        initial_state("shipping rate lookups are slow", "shipping-service", ["slow responses"], incident_id="INC-LEAK"),
        {"configurable": {"thread_id": "leakage-run"}},
    )
    assert seen
    # The mocked tool calls name checkout-service; those are the fixture's own
    # arguments, so only verbatim ground truth is checked for the whole run.
    words = [_words(text) for text in seen]
    truth = _ground_truth_ngrams()
    for tokens in words:
        assert not truth & {tuple(tokens[i:i + NGRAM]) for i in range(len(tokens) - NGRAM + 1)}


def test_retrieval_corpus_quotes_no_ground_truth():
    truth = _ground_truth_ngrams()
    runbooks = json.loads((REPO_ROOT / "data" / "synthetic" / "runbooks.json").read_text(encoding="utf-8"))
    for document in runbooks:
        words = _words(document["content"])
        hits = truth & {tuple(words[i:i + NGRAM]) for i in range(len(words) - NGRAM + 1)}
        assert not hits, (document["doc_id"], hits)


def test_agent_visible_alerts_name_no_fault():
    from chaos.schemas import to_agent_visible_alert

    forbidden = re.compile(r"sigkill|kill|netem|stress|inject|latency injection|terminat", re.IGNORECASE)
    for scenario in load_all_scenarios().values():
        text = json.dumps(to_agent_visible_alert(scenario).model_dump())
        assert not forbidden.search(text.replace("chaos-testbed", "")), scenario.scenario_id


def test_replay_runs_cannot_retrieve_earlier_postmortems():
    from app.agent.investigation.run_context import RunContext, use_run_context

    retrieval_router.add_trusted_postmortem({
        "doc_id": "postmortem-x", "service": "checkout-service", "section": "checkout-service: Postmortem - zebra",
        "text": "zebra quagga root cause", "trust_level": "high",
    })
    live = retrieval_router.retrieve_context_chunks("zebra quagga", service="checkout-service")
    assert [chunk["doc_id"] for chunk in live] == ["postmortem-x"]
    with use_run_context(RunContext(static_knowledge_only=True)):
        assert retrieval_router.retrieve_context_chunks("zebra quagga", service="checkout-service") == []


def test_default_retrieval_never_calls_a_paid_embedder(monkeypatch):
    from app.agent.investigation import retrieval

    def forbidden():
        raise AssertionError("lexical mode must not build an embedding client")

    monkeypatch.delenv("ARGUS_RETRIEVAL_MODE", raising=False)
    monkeypatch.setattr(retrieval, "get_embedder", forbidden)
    assert retrieval_router.retrieve_context_chunks("redis connection pool exhausted", service="cart-service")


def test_the_gated_prompt_and_schema_contain_no_answer():
    from app.agent.investigation import gated

    state = {"alert_text": "alert", "service": "svc", "evidence": []}
    texts = {
        "system": gated.SYSTEM_PROMPT,
        "diagnosis prompt": gated.build_diagnosis_prompt(state, {"e1"}, "", ""),
        "schema": json.dumps(gated.GatedDiagnosis.model_json_schema()),
    }
    for name, text in texts.items():
        assert leaks(text) == [], name
