"""M7 post-baseline integrity pass, Part 7: typed runner error classification
for future live benchmark runs.

This module is new, additive tooling for runs *after* `ARGUS_E2E_BASELINE_V1`.
It does not reclassify, reformat, or otherwise touch the already-frozen INC-002
record in `backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/records.json`
(`evaluation_errors: ["graph_execution_error: RuntimeError: Invalid LLM request
for tool_calling; credential rotation will not fix this request."]`,
`failure_categories` includes `evaluation_failure`, not `provider_failure`) --
that string was produced by `evaluations.live_runner._classify_error()` (kept
unchanged, still used to populate the frozen `IncidentEvaluationRecord.evaluation_errors`
field format) and remains exactly as persisted.

`classify_execution_error()` is additional, independently-tested detail
intended for the per-incident provenance sidecar (never the frozen record
schema itself), preferring structured signal over message substring matching:

1. Typed/structured provider attributes -- when the caller's `RuntimeError`
   was raised `from` an underlying typed provider exception (as
   `app.providers.llm.groq.GroqFailoverClient` always does), this walks
   `error.__cause__` and reuses that module's own existing structured
   detectors (`is_rate_limit_error`, `is_auth_error`,
   `is_invalid_request_error`, `is_model_error`, `_http_status_from_error`) --
   the same functions production code already trusts to route retries, not a
   reimplementation.
2. `EvaluationBoundaryViolation` (evaluations.boundary) as an explicit, typed
   runner-domain exception.
3. Message-substring matching only as the last, explicitly-labeled fallback
   tier, for errors this module cannot otherwise identify (e.g. a raw pymongo/
   redis exception with no provider status-code shape).

Secrets are redacted before any message is classified or stored -- reuses the
exact same environment-variable scrub `evaluations.live_runner` already
applies.
"""

import os
from typing import Literal

from evaluations.metric_schemas import StrictEvaluationModel

ErrorDomain = Literal["provider", "retrieval", "checkpoint", "graph", "runner", "unknown"]

# Mirrors evaluations.live_runner._SECRET_ENV_VARS -- duplicated deliberately
# (not imported) to keep this module importable with zero dependency on
# live_runner, so it can be unit-tested in complete isolation.
_SECRET_ENV_VARS = ("GROQ_API_KEY", "GROQ_API_KEY_2", "GROQ_API_KEY_3", "OPENAI_API_KEY", "MONGODB_URI", "REDIS_URL", "JWT_SECRET")


def redact_secrets(text: str) -> str:
    for var in _SECRET_ENV_VARS:
        value = os.getenv(var, "")
        if value and value in text:
            text = text.replace(value, f"[REDACTED:{var}]")
    return text


class EvaluationExecutionError(StrictEvaluationModel):
    domain: ErrorDomain
    provider: str | None
    error_code: str
    retryable: bool | None
    exception_type: str
    sanitized_message: str


def _classify_via_groq_provider_helpers(cause: BaseException, *, exception_type: str, text: str) -> EvaluationExecutionError | None:
    """Tier 1: structured provider detection, reusing
    `app.providers.llm.groq`'s own existing status-code-aware helpers against
    the original chained exception (`error.__cause__`) rather than the
    outer, generic `RuntimeError` `GroqFailoverClient` raises. Returns `None`
    if this exception does not look like a Groq-classifiable error at all, so
    the caller can fall through to the next tier."""
    try:
        from app.providers.llm.groq import (
            _http_status_from_error,
            is_auth_error,
            is_invalid_request_error,
            is_model_error,
            is_rate_limit_error,
        )
    except ImportError:
        return None

    status = _http_status_from_error(cause)
    code_suffix = f"http_{status}" if status is not None else None

    if is_rate_limit_error(cause):
        return EvaluationExecutionError(
            domain="provider", provider="groq", error_code=code_suffix or "rate_limited",
            retryable=True, exception_type=exception_type, sanitized_message=text,
        )
    if is_auth_error(cause):
        return EvaluationExecutionError(
            domain="provider", provider="groq", error_code=code_suffix or "authentication_failed",
            retryable=False, exception_type=exception_type, sanitized_message=text,
        )
    if is_invalid_request_error(cause) and not is_model_error(cause):
        return EvaluationExecutionError(
            domain="provider", provider="groq", error_code=code_suffix or "invalid_request",
            retryable=False, exception_type=exception_type, sanitized_message=text,
        )
    if is_model_error(cause):
        return EvaluationExecutionError(
            domain="provider", provider="groq", error_code=code_suffix or "model_unavailable",
            retryable=False, exception_type=exception_type, sanitized_message=text,
        )
    return None


def classify_execution_error(error: BaseException) -> EvaluationExecutionError:
    exception_type = type(error).__name__
    text = redact_secrets(f"{exception_type}: {error}")[:500]

    try:
        from evaluations.boundary import EvaluationBoundaryViolation
        if isinstance(error, EvaluationBoundaryViolation):
            return EvaluationExecutionError(
                domain="runner", provider=None, error_code="forbidden_node_reached",
                retryable=False, exception_type=exception_type, sanitized_message=text,
            )
    except ImportError:
        pass

    # Tier 1: structured provider attributes, via the chained cause if present
    # (GroqFailoverClient always raises the outer RuntimeError `from error`).
    cause = error.__cause__ if error.__cause__ is not None else error
    structured = _classify_via_groq_provider_helpers(cause, exception_type=exception_type, text=text)
    if structured is not None:
        return structured

    # Tier 2 (fallback): message-substring matching only, explicitly labeled
    # as the lowest-confidence tier -- used only when no structured signal
    # from tier 1 was available.
    lowered = text.lower()
    if "openai" in lowered or "embedding" in lowered:
        return EvaluationExecutionError(
            domain="provider", provider="openai", error_code="embedding_error",
            retryable=None, exception_type=exception_type, sanitized_message=text,
        )
    if "pymongo" in lowered or "mongo" in lowered:
        return EvaluationExecutionError(
            domain="retrieval", provider="mongodb_atlas", error_code="mongo_error",
            retryable=None, exception_type=exception_type, sanitized_message=text,
        )
    if "redis" in lowered or "checkpoint" in lowered:
        return EvaluationExecutionError(
            domain="checkpoint", provider="redis", error_code="checkpointer_error",
            retryable=None, exception_type=exception_type, sanitized_message=text,
        )
    if "groq" in lowered or "rate limit" in lowered or "rate_limit" in lowered or "429" in lowered:
        return EvaluationExecutionError(
            domain="provider", provider="groq", error_code="groq_error",
            retryable=None, exception_type=exception_type, sanitized_message=text,
        )
    if not lowered.strip():
        return EvaluationExecutionError(
            domain="unknown", provider=None, error_code="empty_error",
            retryable=None, exception_type=exception_type, sanitized_message=text,
        )

    return EvaluationExecutionError(
        domain="graph", provider=None, error_code="graph_execution_error",
        retryable=None, exception_type=exception_type, sanitized_message=text,
    )
