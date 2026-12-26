import os
import time
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import datetime, timezone

from langchain_core.callbacks import get_usage_metadata_callback
from langchain_groq import ChatGroq

from app.agent.investigation.budget import BudgetExhausted, current_budget
from app.providers.llm import routing


PRIMARY_MODEL, FALLBACK_MODEL = routing.DEFAULT_ROUTES[routing.DIAGNOSIS]
#: Room reserved for the reply when estimating a call's size.
OUTPUT_TOKEN_ALLOWANCE = 1_500
GROQ_KEY_SLOTS = ("GROQ_API_KEY", "GROQ_API_KEY_2", "GROQ_API_KEY_3")
MAX_RATE_LIMIT_SLEEP_SECONDS = 5
TRANSIENT_RETRY_SECONDS = 1
LLM_FAILOVER_EVENTS: list[dict] = []


def get_configured_groq_keys() -> list[tuple[str, str]]:
    configured = []
    for slot in GROQ_KEY_SLOTS:
        value = os.getenv(slot, "").strip()
        if value:
            configured.append((slot, value))
    if not configured:
        raise RuntimeError("No Groq API keys configured. Expected one of: " + ", ".join(GROQ_KEY_SLOTS))
    return configured


def _keys_for(model: str) -> list[tuple[str, str]]:
    spec = routing.MODELS.get(model)
    if spec and spec.provider == "openai":
        value = os.getenv("OPENAI_API_KEY", "").strip()
        if not value:
            raise RuntimeError("OPENAI_API_KEY is not configured.")
        return [("OPENAI_API_KEY", value)]
    return get_configured_groq_keys()


def _http_status_from_error(error: Exception) -> int | None:
    if isinstance(getattr(error, "status_code", None), int):
        return error.status_code
    response = getattr(error, "response", None)
    if response is not None and isinstance(getattr(response, "status_code", None), int):
        return response.status_code
    return None


def is_rate_limit_error(error: Exception) -> bool:
    status_code = _http_status_from_error(error)
    if status_code == 429:
        return True
    error_name = type(error).__name__.lower()
    if "ratelimit" in error_name or "rate_limit" in error_name:
        return True
    message = str(error).lower()
    return (
        "rate limit" in message
        or "rate_limit" in message
        or "too many requests" in message
        or "status code: 429" in message
        or "error code: 429" in message
    )


def is_auth_error(error: Exception) -> bool:
    status_code = _http_status_from_error(error)
    if status_code in (401, 403):
        return True
    error_name = type(error).__name__.lower()
    return "authentication" in error_name or "permission" in error_name


def is_invalid_request_error(error: Exception) -> bool:
    return _http_status_from_error(error) in (400, 404, 405, 422)


def is_model_error(error: Exception) -> bool:
    status_code = _http_status_from_error(error)
    message = str(error).lower()
    return (
        status_code == 404
        or "model_not_found" in message
        or "model not found" in message
        or "model unavailable" in message
        or "decommissioned" in message
    )


def _retry_after_seconds(error: Exception) -> float | None:
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", None) if response is not None else None
    if not headers:
        return None
    retry_after = headers.get("retry-after")
    if retry_after is None:
        return None
    try:
        return float(retry_after)
    except (TypeError, ValueError):
        return None


def _record_failover_event(
    *,
    invocation_type: str,
    model: str,
    key_slot: str,
    attempt: int,
    outcome: str,
    failure_type: str | None = None,
    retry_after: float | None = None,
):
    LLM_FAILOVER_EVENTS.append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "invocation_type": invocation_type,
        "model": model,
        "key_slot": key_slot,
        "attempt": attempt,
        "outcome": outcome,
        "failure_type": failure_type,
        "retry_after": retry_after,
    })


class GroqFailoverClient:
    def __init__(
        self,
        primary_model: str = PRIMARY_MODEL,
        fallback_model: str = FALLBACK_MODEL,
        temperature: float = 0,
        route_by_task: bool = False,
    ):
        self.models = (primary_model, fallback_model)
        self.temperature = temperature
        self.route_by_task = route_by_task

    def _build(self, model: str, api_key: str):
        spec = routing.MODELS.get(model)
        if spec and spec.provider == "openai":
            from langchain_openai import ChatOpenAI

            # No retries inside the library, so every billed request is recorded.
            options = {} if spec.fixed_temperature else {"temperature": self.temperature}
            return ChatOpenAI(model=model, api_key=api_key, max_retries=0, timeout=120, **options)
        return ChatGroq(model=model, temperature=self.temperature, api_key=api_key)

    def _invoke_candidate(self, *, model: str, key_slot: str, api_key: str, invocation_type: str, invoke_fn: Callable):
        transient_attempt = 0
        rate_limit_retry_used = False
        while True:
            attempt = transient_attempt + 1
            try:
                result = self._call(model, invocation_type, invoke_fn, api_key)
                _record_failover_event(invocation_type=invocation_type, model=model, key_slot=key_slot, attempt=attempt, outcome="success")
                return result
            except (routing.RateBudgetExceeded, routing.SpendLimitReached, routing.ModelConfigurationError, BudgetExhausted):
                # Refused locally, before any request. Retrying cannot help.
                _record_failover_event(invocation_type=invocation_type, model=model, key_slot=key_slot, attempt=attempt, outcome="refused_locally", failure_type="local_limit")
                raise
            except Exception as error:
                retry_after = _retry_after_seconds(error)

                if is_rate_limit_error(error):
                    _record_failover_event(
                        invocation_type=invocation_type,
                        model=model,
                        key_slot=key_slot,
                        attempt=attempt,
                        outcome="rate_limited",
                        failure_type="rate_limit",
                        retry_after=retry_after,
                    )
                    if not rate_limit_retry_used and retry_after is not None and retry_after <= MAX_RATE_LIMIT_SLEEP_SECONDS:
                        rate_limit_retry_used = True
                        time.sleep(retry_after)
                        continue
                    raise

                if is_auth_error(error):
                    _record_failover_event(invocation_type=invocation_type, model=model, key_slot=key_slot, attempt=attempt, outcome="auth_failed", failure_type="authentication")
                    raise

                if is_invalid_request_error(error) and not is_model_error(error):
                    _record_failover_event(invocation_type=invocation_type, model=model, key_slot=key_slot, attempt=attempt, outcome="invalid_request", failure_type="invalid_request")
                    raise RuntimeError(f"Invalid LLM request for {invocation_type}; credential rotation will not fix this request.") from error

                if is_model_error(error):
                    _record_failover_event(invocation_type=invocation_type, model=model, key_slot=key_slot, attempt=attempt, outcome="model_failed", failure_type="model")
                    raise

                _record_failover_event(invocation_type=invocation_type, model=model, key_slot=key_slot, attempt=attempt, outcome="transient_failed", failure_type="transient")
                if transient_attempt == 0:
                    transient_attempt += 1
                    time.sleep(TRANSIENT_RETRY_SECONDS)
                    continue
                raise

    def _call(self, model: str, invocation_type: str, invoke_fn: Callable, api_key: str):
        """One request, inside the rate, concurrency and spend limits."""
        routed = model in routing.MODELS
        if self.route_by_task:
            routing.require_capability(model, invocation_type)
        estimate = self._estimate
        ledger = routing.SpendLedger()
        slot = None
        if routed:
            ledger.check(routing.estimated_cost(model, estimate, OUTPUT_TOKEN_ALLOWANCE))
            slot = routing.limiter.acquire(model, estimate + OUTPUT_TOKEN_ALLOWANCE, routing.max_wait_seconds())
        budget = current_budget()
        if budget:
            budget.before_model_call(estimate)
        with routing.concurrency_slot(), get_usage_metadata_callback() as usage:
            started = time.perf_counter()
            try:
                result = invoke_fn(self._build(model, api_key))
            except Exception as error:
                # A refused request used no tokens. Counting its estimate
                # throttles later calls and can exhaust the daily limit.
                if slot is not None and (is_rate_limit_error(error) or getattr(error, "status_code", None) == 413):
                    routing.limiter.settle(slot, 0)
                raise
            latency = time.perf_counter() - started
        totals = list(usage.usage_metadata.values())
        input_tokens = sum(t.get("input_tokens", 0) for t in totals) if totals else None
        output_tokens = sum(t.get("output_tokens", 0) for t in totals) if totals else None
        cost = None
        if routed:
            # Without reported usage, charge the estimate rather than nothing.
            billed_in = estimate if input_tokens is None else input_tokens
            billed_out = OUTPUT_TOKEN_ALLOWANCE if output_tokens is None else output_tokens
            cost = routing.estimated_cost(model, billed_in, billed_out)
            routing.limiter.settle(slot, billed_in + billed_out)
            ledger.add(model, billed_in, billed_out, cost)
        if budget:
            budget.add_tokens(estimate if input_tokens is None else input_tokens, output_tokens or 0)
        routing.note_call({
            "model": model, "invocation_type": invocation_type, "input_tokens": input_tokens,
            "output_tokens": output_tokens, "latency_seconds": round(latency, 3), "estimated_cost_usd": cost,
        })
        return result

    def _invoke(self, invocation_type: str, invoke_fn: Callable, *, payload=None, schema=None):
        self._estimate = len(str(payload)) // 4
        models = routing.models_for(routing.task_for(invocation_type, schema)) if self.route_by_task else self.models
        last_error = None
        for position, model in enumerate(models):
            if position:
                # Never a silent substitution: say which model and why.
                _record_failover_event(
                    invocation_type=invocation_type, model=model, key_slot="-", attempt=0, outcome="fallback_selected",
                    failure_type=f"{models[position - 1]} failed: {type(last_error).__name__}",
                )
                routing.note_call({
                    "model": model, "invocation_type": invocation_type, "fallback_from": models[position - 1],
                    "reason": type(last_error).__name__, "input_tokens": 0, "output_tokens": 0, "estimated_cost_usd": 0.0,
                })
            model_unavailable = False
            for key_slot, api_key in _keys_for(model):
                if model_unavailable:
                    break
                try:
                    return self._invoke_candidate(
                        model=model,
                        key_slot=key_slot,
                        api_key=api_key,
                        invocation_type=invocation_type,
                        invoke_fn=invoke_fn,
                    )
                except (routing.SpendLimitReached, routing.ModelConfigurationError, BudgetExhausted):
                    raise
                except routing.RateBudgetExceeded as error:
                    # Another key of the same organisation shares the limit.
                    last_error = error
                    break
                except RuntimeError as error:
                    if "Invalid LLM request" in str(error):
                        raise
                    last_error = error
                except Exception as error:
                    last_error = error
                    if is_model_error(error):
                        model_unavailable = True
                        break
        raise RuntimeError("All configured Groq model/key candidates failed.") from last_error

    def invoke(self, messages):
        return self._invoke("plain", lambda candidate: candidate.invoke(messages), payload=messages)

    def invoke_structured(self, schema, messages):
        return self._invoke(
            "structured",
            lambda candidate: candidate.with_structured_output(
                schema, **routing.structured_options(getattr(candidate, "model_name", None))
            ).invoke(messages),
            payload=messages, schema=schema,
        )

    def invoke_with_tools(self, messages, tools):
        return self._invoke("tool_calling", lambda candidate: candidate.bind_tools(tools).invoke(messages), payload=messages)


llm_client = GroqFailoverClient(route_by_task=True)


def llm_failover_summary() -> dict:
    grouped = defaultdict(Counter)
    for event in LLM_FAILOVER_EVENTS:
        grouped[(event["model"], event["key_slot"])][event["outcome"]] += 1
    return {f"{model}:{key_slot}": dict(counts) for (model, key_slot), counts in grouped.items()}
