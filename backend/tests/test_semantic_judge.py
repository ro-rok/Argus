"""M9.7: offline tests for `app.agent.investigation.semantic_judge` --
degradation behavior only (no live provider call in this file; see
test_semantic_grounding_real_inc_falsification.py for the live-marked
tests)."""

import pytest

from app.agent.investigation import semantic_judge as sj


def test_no_configured_provider_path_returns_none_without_raising(monkeypatch):
    class FakeSettings:
        openai_api_key = ""

    monkeypatch.setattr(sj, "get_settings", lambda: FakeSettings())
    output, status = sj.call_semantic_judge(assertion_field="failure_mechanism", assertion_value="x", evidence_payload=[])
    assert output is None
    assert status == "no_configured_provider_path"


def test_provider_call_failure_degrades_safely_never_raises(monkeypatch):
    class FakeSettings:
        openai_api_key = "sk-fake"

    class ExplodingChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, schema):
            raise RuntimeError("simulated provider outage")

    monkeypatch.setattr(sj, "get_settings", lambda: FakeSettings())
    monkeypatch.setattr("langchain_openai.ChatOpenAI", ExplodingChatOpenAI)

    output, status = sj.call_semantic_judge(assertion_field="failure_mechanism", assertion_value="x", evidence_payload=[{"evidence_id": "t:1"}])
    assert output is None
    assert "judge_call_failed" in status


def test_structured_output_failure_after_all_candidates_degrades_safely(monkeypatch):
    """Every candidate model raising (e.g. invalid schema response) must
    still return (None, status) rather than propagate an exception into the
    production graph."""

    class FakeSettings:
        openai_api_key = "sk-fake"

    class BadStructuredClient:
        def invoke(self, prompt):
            raise ValueError("model did not return valid structured output")

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, schema):
            return BadStructuredClient()

    monkeypatch.setattr(sj, "get_settings", lambda: FakeSettings())
    monkeypatch.setattr("langchain_openai.ChatOpenAI", FakeChatOpenAI)

    output, status = sj.call_semantic_judge(assertion_field="root_cause_component", assertion_value="payment-service", evidence_payload=[])
    assert output is None
    assert status.startswith("judge_call_failed")


def test_invalid_support_status_from_model_is_rejected_and_next_candidate_tried(monkeypatch):
    class FakeSettings:
        openai_api_key = "sk-fake"

    class WeirdOutput:
        support_status = "definitely maybe"
        reason = "unhelpful"

    class WeirdClient:
        def invoke(self, prompt):
            return WeirdOutput()

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, schema):
            return WeirdClient()

    monkeypatch.setattr(sj, "get_settings", lambda: FakeSettings())
    monkeypatch.setattr("langchain_openai.ChatOpenAI", FakeChatOpenAI)

    output, status = sj.call_semantic_judge(assertion_field="failure_mechanism", assertion_value="x", evidence_payload=[])
    assert output is None


def test_overlong_reason_is_truncated_not_rejected(monkeypatch):
    class FakeSettings:
        openai_api_key = "sk-fake"

    class GoodOutput:
        support_status = "supported"
        supported_evidence_ids = ["t:1"]
        unsupported_evidence_ids = []
        contradicting_evidence_ids = []
        reason = "x" * (sj.MAX_JUDGE_REASON_CHARS + 200)

        def model_copy(self, update):
            for key, value in update.items():
                setattr(self, key, value)
            return self

    class GoodClient:
        def invoke(self, prompt):
            return GoodOutput()

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, schema):
            return GoodClient()

    monkeypatch.setattr(sj, "get_settings", lambda: FakeSettings())
    monkeypatch.setattr("langchain_openai.ChatOpenAI", FakeChatOpenAI)

    output, model = sj.call_semantic_judge(assertion_field="failure_mechanism", assertion_value="x", evidence_payload=[])
    assert output is not None
    assert len(output.reason) <= sj.MAX_JUDGE_REASON_CHARS + len("...[truncated]")
    assert model == sj.DEFAULT_JUDGE_MODEL_CANDIDATES[0] == "gpt-6.1-terra"


def test_prompt_never_includes_ground_truth_style_keys():
    prompt = sj._build_judge_prompt("failure_mechanism", "Payment dependency timeout", [{"evidence_id": "t:1", "source": "tool_result"}])
    for forbidden in ("expected_", "ground_truth", "chaos_scenario", "scenario_id", "root_cause_derivation"):
        assert forbidden not in prompt
