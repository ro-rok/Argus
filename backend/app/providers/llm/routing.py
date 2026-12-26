"""Which model answers which call, within which limits, at what recorded cost.

- Tasks are routed to the cheapest model considered adequate: a small model for
  triage, planning and postmortem text; the large one for anything that shapes
  the diagnosis.
- A pinned model (`pin_model`) has no fallback, so a controlled evaluation can
  never be answered by something else without it failing.
- Limits are enforced in this process only. Several processes sharing one Groq
  organisation each count separately; the provider's own 429 is the backstop.
- Prices are list prices checked on 2026-12-24. They are estimates, not a bill.
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

LIGHT = "light"
DIAGNOSIS = "diagnosis"


@dataclass(frozen=True)
class ModelSpec:
    model: str
    input_per_million: float
    output_per_million: float
    requests_per_minute: int = 10
    tokens_per_minute: int = 8_000
    tokens_per_day: int = 200_000
    tools: bool = True
    structured_output: bool = True
    preview: bool = False
    parallel_tool_calls: bool = True
    # None keeps the client library's default, a forced tool call.
    structured_method: str | None = None
    # "openai" models are for local evaluation: they can be pinned, never routed.
    provider: str = "groq"
    fixed_temperature: bool = False


# The default limits are the lowest figures seen on Groq's own pages, which
# disagree with each other; raise them with ARGUS_MODEL_LIMITS for a paid tier.
MODELS = {
    spec.model: spec
    for spec in (
        ModelSpec("openai/gpt-oss-120b", 0.33, 0.71, parallel_tool_calls=False),
        # Misspells the forced tool name, which Groq rejects; a schema does not.
        ModelSpec("openai/gpt-oss-20b", 0.17, 0.36, parallel_tool_calls=False, structured_method="json_schema"),
        ModelSpec("qwen/qwen3.8-27b", 0.80, 4.00, preview=True),
        # OpenAI prices are from third-party listings, not OpenAI's own page.
        ModelSpec(
            "gpt-6-luna", 0.10, 0.50, requests_per_minute=60, tokens_per_minute=200_000, tokens_per_day=2_000_000,
            structured_method="function_calling", provider="openai", fixed_temperature=True,
        ),
        ModelSpec(
            "gpt-6.1-terra", 1.00, 5.00, requests_per_minute=60, tokens_per_minute=200_000, tokens_per_day=2_000_000,
            structured_method="function_calling", provider="openai", fixed_temperature=True,
        ),
    )
}

DEFAULT_ROUTES = {
    DIAGNOSIS: ("openai/gpt-oss-120b", "qwen/qwen3.8-27b"),
    LIGHT: ("openai/gpt-oss-20b", "openai/gpt-oss-120b"),
}
_ROUTE_ENV = {
    DIAGNOSIS: ("ARGUS_MODEL_DIAGNOSIS", "ARGUS_MODEL_DIAGNOSIS_FALLBACK"),
    LIGHT: ("ARGUS_MODEL_LIGHT", "ARGUS_MODEL_LIGHT_FALLBACK"),
}
_LIGHT_SCHEMAS = frozenset({"TriageResult"})


class ModelConfigurationError(RuntimeError):
    pass


class RateBudgetExceeded(RuntimeError):
    """Staying within the limits would take longer than the configured wait."""


class SpendLimitReached(RuntimeError):
    pass


def model_spec(model: str) -> ModelSpec:
    spec = MODELS.get(model)
    if spec is None:
        raise ModelConfigurationError(f"model {model!r} is not in the capability registry: {sorted(MODELS)}")
    overrides = json.loads(os.getenv("ARGUS_MODEL_LIMITS", "") or "{}").get(model, {})
    allowed = {"requests_per_minute", "tokens_per_minute", "tokens_per_day"}
    return replace(spec, **{key: int(value) for key, value in overrides.items() if key in allowed})


def task_for(invocation_type: str, schema=None) -> str:
    if invocation_type == "plain" or (schema is not None and schema.__name__ in _LIGHT_SCHEMAS):
        return LIGHT
    return DIAGNOSIS


_PINNED: ContextVar[str | None] = ContextVar("argus_pinned_model", default=None)
_CALLS: ContextVar[list | None] = ContextVar("argus_model_calls", default=None)


@contextmanager
def pin_model(model: str):
    model_spec(model)
    token = _PINNED.set(model)
    try:
        yield
    finally:
        _PINNED.reset(token)


def one_tool_call_per_turn(task: str = DIAGNOSIS) -> bool:
    """True when the model that will answer can only ask for one tool at a time."""
    return not model_spec(models_for(task)[0]).parallel_tool_calls


def models_for(task: str) -> tuple[str, ...]:
    pinned = _PINNED.get()
    if pinned:
        return (pinned,)
    chosen = [os.getenv(name, "").strip() or default for name, default in zip(_ROUTE_ENV[task], DEFAULT_ROUTES[task])]
    for model in chosen:
        if model in MODELS and MODELS[model].provider != "groq":
            raise ModelConfigurationError(f"{model} is for pinned local evaluation and cannot be a service route")
    return tuple(dict.fromkeys(chosen))


def require_capability(model: str, invocation_type: str) -> None:
    spec = model_spec(model)
    if invocation_type == "tool_calling" and not spec.tools:
        raise ModelConfigurationError(f"{model} does not support tool calling")
    if invocation_type == "structured" and not spec.structured_output:
        raise ModelConfigurationError(f"{model} does not support structured output")


@contextmanager
def record_calls():
    """Collects one entry per completed model call made inside the block."""
    calls: list[dict] = []
    token = _CALLS.set(calls)
    try:
        yield calls
    finally:
        _CALLS.reset(token)


def estimated_cost(model: str, input_tokens: int, output_tokens: int) -> float | None:
    spec = MODELS.get(model)
    if spec is None:
        return None
    return (input_tokens * spec.input_per_million + output_tokens * spec.output_per_million) / 1_000_000


def note_call(entry: dict) -> None:
    calls = _CALLS.get()
    if calls is not None:
        calls.append(entry)


def usage_summary(calls: list[dict]) -> dict:
    by_model: dict[str, dict] = {}
    for call in calls:
        row = by_model.setdefault(call["model"], {"calls": 0, "input_tokens": 0, "output_tokens": 0, "estimated_cost_usd": 0.0})
        row["calls"] += 1
        row["input_tokens"] += call.get("input_tokens") or 0
        row["output_tokens"] += call.get("output_tokens") or 0
        row["estimated_cost_usd"] = round(row["estimated_cost_usd"] + (call.get("estimated_cost_usd") or 0), 6)
    return {
        "by_model": by_model,
        "estimated_cost_usd": round(sum(row["estimated_cost_usd"] for row in by_model.values()), 6),
        "calls_without_usage": sum(1 for call in calls if call.get("input_tokens") is None),
        "price_basis": "list prices checked 2026-12-24; not a provider bill",
    }


class SpendLedger:
    """An append-only file of estimated spend. Active only when
    `ARGUS_SPEND_LEDGER` is set, which every paid test run must do."""

    def __init__(self, path: str | None = None, limit_usd: float | None = None):
        self.path = path if path is not None else os.getenv("ARGUS_SPEND_LEDGER", "")
        self.limit_usd = limit_usd if limit_usd is not None else float(os.getenv("ARGUS_BUDGET_USD", "1.50"))

    def total(self) -> float:
        if not self.path or not Path(self.path).is_file():
            return 0.0
        lines = Path(self.path).read_text(encoding="utf-8").splitlines()
        return sum(json.loads(line)["estimated_cost_usd"] for line in lines if line.strip())

    def check(self, upcoming_usd: float) -> None:
        if self.path and self.total() + upcoming_usd > self.limit_usd:
            raise SpendLimitReached(f"spend ledger would exceed ${self.limit_usd:.2f}")

    def add(self, model: str, input_tokens: int, output_tokens: int, cost_usd: float) -> None:
        if not self.path:
            return
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "model": model, "input_tokens": input_tokens, "output_tokens": output_tokens,
            "estimated_cost_usd": round(cost_usd, 6),
        }
        with open(self.path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")


def structured_options(model: str | None) -> dict:
    spec = MODELS.get(model)
    return {"method": spec.structured_method} if spec and spec.structured_method else {}


class RateLimiter:
    """Sliding-window request and token limits per model."""

    def __init__(self, clock=time.monotonic, sleep=None):
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._windows: dict[str, deque] = {}

    def _wait_needed(self, spec: ModelSpec, tokens: int, now: float) -> float:
        window = self._windows.setdefault(spec.model, deque())
        while window and now - window[0][0] >= 86_400:
            window.popleft()
        if sum(used for _, used in window) + tokens > spec.tokens_per_day:
            return float("inf")
        minute = [(at, used) for at, used in window if now - at < 60]
        over_requests = len(minute) + 1 > spec.requests_per_minute
        # A single call larger than the whole minute budget is let through on an
        # empty window, or it could never run at all.
        spent = sum(used for _, used in minute)
        over_tokens = spent > 0 and spent + tokens > spec.tokens_per_minute
        return max(0.05, 60 - (now - minute[0][0])) if (over_requests or over_tokens) else 0.0

    def acquire(self, model: str, tokens: int, max_wait: float) -> list:
        """Reserves a slot and returns it, so the real usage can replace the estimate."""
        spec = model_spec(model)
        waited = 0.0
        while True:
            with self._lock:
                now = self._clock()
                wait = self._wait_needed(spec, tokens, now)
                if wait == 0.0:
                    slot = [now, tokens]
                    self._windows[model].append(slot)
                    return slot
            if waited + wait > max_wait:
                raise RateBudgetExceeded(f"{model} rate limit needs more than {max_wait:.0f}s")
            (self._sleep or time.sleep)(wait)
            waited += wait

    @staticmethod
    def settle(slot: list, actual_tokens: int) -> None:
        slot[1] = actual_tokens


limiter = RateLimiter()
_concurrency = threading.BoundedSemaphore(int(os.getenv("ARGUS_LLM_MAX_CONCURRENCY", "2")))


def max_wait_seconds() -> float:
    return float(os.getenv("ARGUS_LLM_MAX_WAIT_SECONDS", "120"))


@contextmanager
def concurrency_slot():
    if not _concurrency.acquire(timeout=max_wait_seconds()):
        raise RateBudgetExceeded("too many concurrent model calls")
    try:
        yield
    finally:
        _concurrency.release()
