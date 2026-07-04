import os
import time
from collections.abc import Callable
from datetime import datetime, timezone

from langchain_groq import ChatGroq


GROQ_KEY_SLOTS = ("GROQ_API_KEY", "GROQ_API_KEY_2", "GROQ_API_KEY_3")
LLM_FAILOVER_EVENTS: list[dict] = []


def get_configured_groq_keys() -> list[tuple[str, str]]:
    return [(slot, os.getenv(slot, "").strip()) for slot in GROQ_KEY_SLOTS if os.getenv(slot, "").strip()]


def _status(error: Exception) -> int | None:
    if isinstance(getattr(error, "status_code", None), int):
        return error.status_code
    response = getattr(error, "response", None)
    return getattr(response, "status_code", None)


def _is_rate_limit(error: Exception) -> bool:
    return _status(error) == 429 or "rate limit" in str(error).lower() or "429" in str(error)


def _event(invocation_type: str, model: str, key_slot: str, outcome: str):
    LLM_FAILOVER_EVENTS.append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "invocation_type": invocation_type,
        "model": model,
        "key_slot": key_slot,
        "outcome": outcome,
    })


class GroqFailoverClient:
    def __init__(self, primary_model: str = "llama-3.3-70b-versatile", fallback_model: str = "openai/gpt-oss-120b", temperature: float = 0):
        self.models = (primary_model, fallback_model)
        self.temperature = temperature

    def _build(self, model: str, api_key: str) -> ChatGroq:
        return ChatGroq(model=model, temperature=self.temperature, api_key=api_key)

    def _invoke(self, invocation_type: str, fn: Callable):
        keys = get_configured_groq_keys()
        if not keys:
            raise RuntimeError("No Groq API keys configured.")
        last_error = None
        for model in self.models:
            for key_slot, api_key in keys:
                try:
                    result = fn(self._build(model, api_key))
                    _event(invocation_type, model, key_slot, "success")
                    return result
                except Exception as error:
                    last_error = error
                    _event(invocation_type, model, key_slot, "rate_limited" if _is_rate_limit(error) else "failed")
                    if _is_rate_limit(error):
                        time.sleep(0)
        raise RuntimeError("All configured Groq model/key candidates failed.") from last_error

    def invoke(self, messages):
        return self._invoke("plain", lambda candidate: candidate.invoke(messages))

    def invoke_structured(self, schema, messages):
        return self._invoke("structured", lambda candidate: candidate.with_structured_output(schema).invoke(messages))

    def invoke_with_tools(self, messages, tools):
        return self._invoke("tool_calling", lambda candidate: candidate.bind_tools(tools).invoke(messages))


llm_client = GroqFailoverClient()
