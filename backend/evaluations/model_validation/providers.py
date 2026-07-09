"""M9.3: model-calling abstraction for the showcase model-validation study.

Every compared model is identified by an explicit (provider, model_id,
model_family, requested_role) tuple -- never silently substituted for a
different model family. A requested model is "available" only when the
configured provider path actually executes the validation request
successfully; a provider/HTTP failure is recorded as its own status, never
silently reclassified as "model unavailable" unless the provider response
itself establishes that (e.g. a 404/model-not-found style error).

Only final structured outputs, usage, latency, and safe diagnostics are
persisted -- never raw provider exceptions with embedded secrets, and never
hidden chain-of-thought (only the bounded `explanation` field on
`ModelDiagnosisOutput` is ever captured).

Reuses the existing production Groq client (`app.providers.llm.groq.
llm_client`) for the "production" row so that row is byte-for-byte the same
client the live agent uses -- not a hand-rolled reimplementation.
"""

from __future__ import annotations

import os
import time
from typing import Literal

from pydantic import BaseModel, ConfigDict

from evaluations.model_validation.diagnosis_schema import ModelDiagnosisOutput
from evaluations.replay.scrub import bound_text, scan_text_for_secrets

RequestedRole = Literal["production", "frontier", "gpt_oss", "llama_secondary"]
AvailabilityStatus = Literal["available", "skipped", "error"]

DEFAULT_FRONTIER_CANDIDATES = ["gpt-5.5", "gpt-5"]
MAX_ERROR_SUMMARY_CHARS = 400


class ModelRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    model_id: str
    model_family: str
    requested_role: RequestedRole
    availability_status: AvailabilityStatus
    skip_reason: str | None = None


class ModelCallResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    row: ModelRow
    status: Literal["ok", "skipped", "error"]
    diagnosis: ModelDiagnosisOutput | None = None
    latency_ms: float | None = None
    token_usage: dict | None = None
    error_summary: str | None = None


def _safe_error_summary(error: Exception) -> str:
    """Scrubs and bounds an exception message before it is ever persisted --
    never leak a raw provider error that could embed a credential."""
    text = str(error)
    for label in scan_text_for_secrets(text):
        text = f"[error message withheld: matched secret pattern {label!r}]"
        break
    return bound_text(f"{type(error).__name__}: {text}", MAX_ERROR_SUMMARY_CHARS)


def _is_model_not_found_error(error: Exception) -> bool:
    message = str(error).lower()
    return any(
        marker in message
        for marker in ("model_not_found", "does not exist", "not found", "invalid model", "unknown model", "decommissioned")
    )


def call_production_model(prompt: str) -> ModelCallResult:
    """The 'production' row: reuses app.providers.llm.groq.llm_client
    directly (the exact client the live investigation agent calls), so this
    row is provably not a reimplementation. GroqFailoverClient may itself
    fail over from primary to fallback on a transient/rate-limit error --
    LLM_FAILOVER_EVENTS is inspected after the call to record which model
    ACTUALLY answered, never assumed from the requested model name alone."""
    from app.providers.llm.groq import LLM_FAILOVER_EVENTS, llm_client
    from app.core.config import get_settings

    settings = get_settings()
    events_before = len(LLM_FAILOVER_EVENTS)
    start = time.perf_counter()
    try:
        diagnosis = llm_client.invoke_structured(ModelDiagnosisOutput, prompt)
        latency_ms = (time.perf_counter() - start) * 1000
        actual_model = settings.groq_primary_model
        for event in LLM_FAILOVER_EVENTS[events_before:]:
            if event["outcome"] == "success":
                actual_model = event["model"]
        row = ModelRow(
            provider="groq",
            model_id=actual_model,
            model_family="llama" if "llama" in actual_model else "gpt-oss",
            requested_role="production",
            availability_status="available",
        )
        return ModelCallResult(row=row, status="ok", diagnosis=diagnosis, latency_ms=latency_ms)
    except Exception as error:  # noqa: BLE001 -- provider failures must be recorded, not raised
        row = ModelRow(
            provider="groq",
            model_id=settings.groq_primary_model,
            model_family="llama",
            requested_role="production",
            availability_status="error",
            skip_reason=_safe_error_summary(error),
        )
        return ModelCallResult(row=row, status="error", error_summary=_safe_error_summary(error))


def call_gpt_oss_model(prompt: str) -> ModelCallResult:
    """Calls gpt-oss-120b via the already-configured Groq provider path
    (settings.groq_fallback_model) -- deliberately explicit, not relying on
    GroqFailoverClient's automatic fallback ordering, so this row always
    reflects an intentional gpt-oss comparison rather than an incidental
    fallback artifact. Never adds a new hosted provider to obtain gpt-oss."""
    from app.core.config import get_settings
    from app.providers.llm.groq import get_configured_groq_keys

    settings = get_settings()
    model_id = settings.groq_fallback_model
    start = time.perf_counter()
    try:
        from langchain_groq import ChatGroq

        api_key = get_configured_groq_keys()[0][1]
        client = ChatGroq(model=model_id, temperature=0, api_key=api_key)
        # Groq's default with_structured_output method (tool-calling) is
        # unreliable for gpt-oss-120b (observed: model emits valid JSON but
        # doesn't wrap it in a tool call, raising a 400). method="json_schema"
        # is Groq's own documented dedicated Structured Output API for
        # supported models -- a provider-API mechanism choice, not prompt
        # tuning or a schema change.
        diagnosis = client.with_structured_output(ModelDiagnosisOutput, method="json_schema").invoke(prompt)
        latency_ms = (time.perf_counter() - start) * 1000
        row = ModelRow(provider="groq", model_id=model_id, model_family="gpt-oss", requested_role="gpt_oss", availability_status="available")
        return ModelCallResult(row=row, status="ok", diagnosis=diagnosis, latency_ms=latency_ms)
    except Exception as error:  # noqa: BLE001
        status: AvailabilityStatus = "skipped" if _is_model_not_found_error(error) else "error"
        row = ModelRow(
            provider="groq",
            model_id=model_id,
            model_family="gpt-oss",
            requested_role="gpt_oss",
            availability_status=status,
            skip_reason=_safe_error_summary(error),
        )
        return ModelCallResult(row=row, status=status, error_summary=_safe_error_summary(error))


def call_frontier_model(prompt: str) -> ModelCallResult:
    """Tries OPENAI_FRONTIER_MODEL if set, else cascades through
    DEFAULT_FRONTIER_CANDIDATES in order, stopping at the first candidate
    the OpenAI API actually accepts. Every attempted candidate's outcome is
    recorded in skip_reason if all fail -- never silently substitutes a
    different model family under the 'frontier' label."""
    from app.core.config import get_settings

    settings = get_settings()
    if not settings.openai_api_key:
        row = ModelRow(
            provider="openai",
            model_id=os.getenv("OPENAI_FRONTIER_MODEL", DEFAULT_FRONTIER_CANDIDATES[0]),
            model_family="frontier",
            requested_role="frontier",
            availability_status="skipped",
            skip_reason="no_configured_provider_path: OPENAI_API_KEY is not configured",
        )
        return ModelCallResult(row=row, status="skipped", error_summary=row.skip_reason)

    candidates = [os.getenv("OPENAI_FRONTIER_MODEL")] if os.getenv("OPENAI_FRONTIER_MODEL") else list(DEFAULT_FRONTIER_CANDIDATES)
    attempts: list[str] = []
    for candidate in candidates:
        start = time.perf_counter()
        try:
            from langchain_openai import ChatOpenAI

            client = ChatOpenAI(model=candidate, api_key=settings.openai_api_key, temperature=0)
            diagnosis = client.with_structured_output(ModelDiagnosisOutput).invoke(prompt)
            latency_ms = (time.perf_counter() - start) * 1000
            row = ModelRow(provider="openai", model_id=candidate, model_family="frontier", requested_role="frontier", availability_status="available")
            return ModelCallResult(row=row, status="ok", diagnosis=diagnosis, latency_ms=latency_ms)
        except Exception as error:  # noqa: BLE001
            attempts.append(f"{candidate}: {_safe_error_summary(error)}")
            continue

    row = ModelRow(
        provider="openai",
        model_id=candidates[0],
        model_family="frontier",
        requested_role="frontier",
        availability_status="skipped",
        skip_reason="no_configured_provider_path: " + " | ".join(attempts),
    )
    return ModelCallResult(row=row, status="skipped", error_summary=row.skip_reason)


def call_llama_secondary(prompt: str) -> ModelCallResult:
    """Always skipped: the configured production path (call_production_model)
    already IS the primary Llama model, so a separate 'llama_secondary' row
    would not be distinct from it -- recording a clean skip is more honest
    than duplicating the production row under a different label."""
    from app.core.config import get_settings

    settings = get_settings()
    row = ModelRow(
        provider="groq",
        model_id=settings.groq_primary_model,
        model_family="llama",
        requested_role="llama_secondary",
        availability_status="skipped",
        skip_reason="not_distinct_from_production_path: the configured production model IS this Llama model",
    )
    return ModelCallResult(row=row, status="skipped", error_summary=row.skip_reason)
