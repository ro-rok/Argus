"""A model limited to one tool call per reply still gathers several per round."""
from langchain_core.messages import AIMessage

from app.agent.investigation import nodes


def _state():
    return {"incident_id": "INC-ROUND", "messages": [], "evidence": [], "evidence_rounds": 0, "investigation_plan": "look"}


def _script(monkeypatch, replies):
    seen = []

    def invoke_with_tools(messages, tools):
        seen.append(len(messages))
        calls = replies[len(seen) - 1] if len(seen) <= len(replies) else []
        return AIMessage(content="", tool_calls=[
            {"name": "list_recent_deploys", "args": {"service": service}, "id": f"c{len(seen)}-{i}"}
            for i, service in enumerate(calls)
        ])

    monkeypatch.setattr(nodes.llm_client, "invoke_with_tools", invoke_with_tools)
    return seen


def test_a_sequential_model_is_asked_again_up_to_the_cap(monkeypatch):
    seen = _script(monkeypatch, [["a"], ["b"], ["c"], ["d"], ["e"]])
    result = nodes.gather_evidence_node(_state())
    assert [item["args"]["service"] for item in result["evidence"]] == ["a", "b", "c", "d"]
    assert len({item["evidence_id"] for item in result["evidence"]}) == 4
    assert len(seen) == 4 and seen == sorted(seen)
    assert result["evidence_rounds"] == 1


def test_it_stops_when_the_model_stops_or_repeats_itself(monkeypatch):
    seen = _script(monkeypatch, [["a"], ["a"], ["b"]])
    assert len(nodes.gather_evidence_node(_state())["evidence"]) == 1
    assert len(seen) == 2


def test_a_model_that_returns_several_calls_is_asked_once(monkeypatch):
    monkeypatch.setenv("ARGUS_MODEL_DIAGNOSIS", "qwen/qwen3.8-27b")
    seen = _script(monkeypatch, [["a"], ["b"]])
    assert len(nodes.gather_evidence_node(_state())["evidence"]) == 1
    assert len(seen) == 1
