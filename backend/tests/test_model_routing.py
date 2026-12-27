import pytest
from langchain_core.messages import AIMessage

from app.agent.investigation.schemas import TriageResult
from app.providers.llm import groq, routing


class _Candidate:
    def __init__(self, model, calls, failing):
        self.model, self.calls, self.failing = model, calls, failing

    def invoke(self, messages):
        self.calls.append(self.model)
        if self.model in self.failing:
            error = RuntimeError("model_not_found")
            error.status_code = 404
            raise error
        return AIMessage(content="ok")

    def with_structured_output(self, schema):
        return self


@pytest.fixture
def client(monkeypatch):
    calls, failing = [], set()
    monkeypatch.setattr(groq, "get_configured_groq_keys", lambda: [("GROQ_API_KEY", "k")])
    monkeypatch.setattr(groq.GroqFailoverClient, "_build", lambda self, model, key: _Candidate(model, calls, failing))
    monkeypatch.setattr(routing, "limiter", routing.RateLimiter())
    for name in ("ARGUS_MODEL_DIAGNOSIS", "ARGUS_MODEL_LIGHT", "ARGUS_SPEND_LEDGER", "ARGUS_MODEL_LIMITS"):
        monkeypatch.delenv(name, raising=False)
    return groq.GroqFailoverClient(route_by_task=True), calls, failing


def test_tasks_go_to_their_models(client):
    model_client, calls, _ = client
    model_client.invoke("plan")
    model_client.invoke_structured(TriageResult, "triage")

    class Diagnosis:
        pass

    model_client.invoke_structured(Diagnosis, "diagnose")
    assert calls == ["openai/gpt-oss-20b", "openai/gpt-oss-20b", "openai/gpt-oss-120b"]


@pytest.mark.parametrize("model, options", [
    ("openai/gpt-oss-20b", {"method": "json_schema"}),
    ("openai/gpt-oss-120b", {}),
])
def test_structured_output_method_follows_the_model(client, monkeypatch, model, options):
    model_client, _, _ = client
    seen = []

    class Candidate:
        model_name = model

        def with_structured_output(self, schema, **kwargs):
            seen.append(kwargs)
            return self

        def invoke(self, messages):
            return AIMessage(content="ok")

    monkeypatch.setattr(groq.GroqFailoverClient, "_build", lambda self, name, key: Candidate())
    model_client.invoke_structured(TriageResult, "triage")
    assert seen == [options]


@pytest.mark.parametrize("status", [413, 429])
def test_a_refused_request_does_not_count_as_used_tokens(client, monkeypatch, status):
    model_client, _, _ = client

    class Refused:
        def invoke(self, messages):
            error = RuntimeError("refused")
            error.status_code = status
            raise error

    monkeypatch.setattr(groq.GroqFailoverClient, "_build", lambda self, model, key: Refused())
    with pytest.raises(RuntimeError):
        model_client.invoke("x" * 4_000)
    assert all(used == 0 for window in routing.limiter._windows.values() for _, used in window)
    assert any(routing.limiter._windows.values())  # the request itself is still counted


def test_no_retired_model_is_routed():
    for models in routing.DEFAULT_ROUTES.values():
        assert not any("llama" in model for model in models)


def test_a_fallback_is_recorded_with_its_reason(client):
    model_client, _, failing = client
    failing.add("openai/gpt-oss-20b")
    with routing.record_calls() as calls:
        model_client.invoke("plan")
    assert [c["model"] for c in calls] == ["openai/gpt-oss-120b", "openai/gpt-oss-120b"]
    assert calls[0]["fallback_from"] == "openai/gpt-oss-20b" and calls[0]["reason"]


def test_a_pinned_model_is_never_substituted(client):
    model_client, calls, failing = client
    failing.add("qwen/qwen3.8-27b")
    with routing.pin_model("qwen/qwen3.8-27b"), pytest.raises(RuntimeError, match="candidates failed"):
        model_client.invoke("plan")
    assert set(calls) == {"qwen/qwen3.8-27b"}


def test_unregistered_models_are_refused(client, monkeypatch):
    model_client, calls, _ = client
    monkeypatch.setenv("ARGUS_MODEL_LIGHT", "llama-3.3-70b-versatile")
    with pytest.raises(routing.ModelConfigurationError):
        model_client.invoke("plan")
    assert calls == []


def test_the_spend_limit_stops_before_the_request(client, monkeypatch, tmp_path):
    model_client, calls, _ = client
    monkeypatch.setenv("ARGUS_SPEND_LEDGER", str(tmp_path / "spend.jsonl"))
    monkeypatch.setenv("ARGUS_BUDGET_USD", "0.0000001")
    with pytest.raises(routing.SpendLimitReached):
        model_client.invoke("plan")
    assert calls == []


def test_spend_accumulates_in_the_ledger(client, monkeypatch, tmp_path):
    model_client, _, _ = client
    monkeypatch.setenv("ARGUS_SPEND_LEDGER", str(tmp_path / "spend.jsonl"))
    monkeypatch.setenv("ARGUS_BUDGET_USD", "1")
    model_client.invoke("x" * 4000)
    model_client.invoke("x" * 4000)
    ledger = routing.SpendLedger()
    assert len((tmp_path / "spend.jsonl").read_text().splitlines()) == 2
    # 1000 input and 1500 output tokens per call at gpt-oss-20b list price.
    assert ledger.total() == pytest.approx(2 * (1000 * 0.17 + 1500 * 0.36) / 1_000_000, abs=2e-6)


def test_the_limiter_waits_then_gives_up():
    now = [0.0]
    limiter = routing.RateLimiter(clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s))
    limiter.acquire("openai/gpt-oss-20b", 7_000, max_wait=120)
    limiter.acquire("openai/gpt-oss-20b", 7_000, max_wait=120)
    assert now[0] == pytest.approx(60.0)
    with pytest.raises(routing.RateBudgetExceeded):
        limiter.acquire("openai/gpt-oss-20b", 7_000, max_wait=5)
    with pytest.raises(routing.RateBudgetExceeded):
        limiter.acquire("openai/gpt-oss-20b", 500_000, max_wait=10_000)
