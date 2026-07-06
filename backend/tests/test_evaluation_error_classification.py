"""M7 post-baseline integrity pass, Part 7: typed runner error classification.

Every test here constructs synthetic exceptions -- no real Groq/OpenAI/Mongo/
Redis call anywhere. Proves `classify_execution_error()` prefers structured
provider attributes (via `error.__cause__`, mirroring how
`app.providers.llm.groq.GroqFailoverClient` always chains its outer
`RuntimeError` `from` the original typed exception) over message-substring
matching, and that secrets are redacted before classification.

Does not touch, reclassify, or reference the already-frozen INC-002 record in
`backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/records.json` --
these are independent, synthetic error scenarios only.
"""

import pytest
from pydantic import ValidationError

from evaluations.boundary import EvaluationBoundaryViolation
from evaluations.error_classification import EvaluationExecutionError, classify_execution_error, redact_secrets


class _FakeProviderError(Exception):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def _chained(inner: BaseException, outer_message: str) -> Exception:
    try:
        raise RuntimeError(outer_message) from inner
    except RuntimeError as error:
        return error


def test_rate_limit_error_classified_via_structured_status_code():
    inner = _FakeProviderError("Too Many Requests", status_code=429)
    outer = _chained(inner, "All configured Groq model/key candidates failed.")
    result = classify_execution_error(outer)
    assert result.domain == "provider"
    assert result.provider == "groq"
    assert result.retryable is True
    assert result.error_code == "http_429"


def test_auth_error_classified_via_structured_status_code():
    inner = _FakeProviderError("Unauthorized", status_code=401)
    outer = _chained(inner, "credential problem")
    result = classify_execution_error(outer)
    assert result.domain == "provider"
    assert result.provider == "groq"
    assert result.retryable is False
    assert result.error_code == "http_401"


def test_invalid_tool_calling_request_classified_via_structured_status_code():
    """Same error shape as the real, frozen INC-002 failure -- but this is a
    fresh, synthetic exception object; INC-002's own persisted record is
    never read, touched, or reclassified by this test."""
    inner = _FakeProviderError("Bad Request: malformed tool schema", status_code=400)
    outer = _chained(inner, "Invalid LLM request for tool_calling; credential rotation will not fix this request.")
    result = classify_execution_error(outer)
    assert result.domain == "provider"
    assert result.provider == "groq"
    assert result.retryable is False
    assert result.error_code == "http_400"


def test_model_error_takes_precedence_over_generic_invalid_request_at_404():
    inner = _FakeProviderError("model_not_found: llama-9000 does not exist", status_code=404)
    outer = _chained(inner, "model lookup failed")
    result = classify_execution_error(outer)
    assert result.domain == "provider"
    assert result.provider == "groq"
    assert result.error_code == "http_404"
    assert result.retryable is False


def test_openai_embedding_failure_falls_back_to_message_matching():
    error = ValueError("OpenAI embedding request failed: insufficient_quota")
    result = classify_execution_error(error)
    assert result.domain == "provider"
    assert result.provider == "openai"
    assert result.error_code == "embedding_error"


def test_mongo_failure_falls_back_to_message_matching():
    error = RuntimeError("pymongo.errors.ServerSelectionTimeoutError: connection refused")
    result = classify_execution_error(error)
    assert result.domain == "retrieval"
    assert result.provider == "mongodb_atlas"


def test_redis_checkpointer_failure_falls_back_to_message_matching():
    error = RuntimeError("redis.exceptions.ConnectionError: could not connect to checkpoint store")
    result = classify_execution_error(error)
    assert result.domain == "checkpoint"
    assert result.provider == "redis"


def test_unknown_graph_failure_falls_back_to_graph_domain():
    error = ValueError("something totally unexpected happened inside a node")
    result = classify_execution_error(error)
    assert result.domain == "graph"
    assert result.error_code == "graph_execution_error"


def test_evaluation_boundary_violation_classified_as_runner_domain():
    error = EvaluationBoundaryViolation("forbidden node execute_report was reached")
    result = classify_execution_error(error)
    assert result.domain == "runner"
    assert result.error_code == "forbidden_node_reached"
    assert result.retryable is False


def test_secret_values_are_redacted_before_classification(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "sk-supersecretvalue12345")
    error = RuntimeError("request failed with key sk-supersecretvalue12345 attached")
    result = classify_execution_error(error)
    assert "sk-supersecretvalue12345" not in result.sanitized_message
    assert "REDACTED" in result.sanitized_message


def test_redact_secrets_helper_is_a_noop_when_no_secret_present(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert redact_secrets("plain text with nothing sensitive") == "plain text with nothing sensitive"


def test_evaluation_execution_error_forbids_unknown_fields():
    valid_kwargs = dict(domain="graph", provider=None, error_code="x", retryable=None, exception_type="ValueError", sanitized_message="m")
    EvaluationExecutionError(**valid_kwargs)  # sanity: valid construction succeeds
    with pytest.raises(ValidationError):
        EvaluationExecutionError(**valid_kwargs, unexpected_field="oops")
