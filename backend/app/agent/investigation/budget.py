"""Hard limits on one investigation (`ARGUS_INVESTIGATION_BUDGET_V1`).

An entry point installs a budget around `graph.invoke`; every model request and
tool call is counted against it and refused once a limit is reached. The
counters live on one shared object, so the copied contexts LangGraph runs nodes
in all see them.
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field


class BudgetExhausted(RuntimeError):
    """A limit of this investigation was reached; nothing further is sent."""


@dataclass
class InvestigationBudget:
    max_rounds: int = 2
    max_tool_calls: int = 20
    max_model_calls: int = 14
    max_input_tokens: int = 90_000
    max_output_tokens: int = 24_000
    deadline_seconds: float = 900.0
    tool_calls: int = 0
    model_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    stopped_because: str | None = None
    started_at: float = field(default_factory=time.monotonic)

    def _stop(self, reason: str):
        self.stopped_because = self.stopped_because or reason
        raise BudgetExhausted(reason)

    def check_deadline(self) -> None:
        if time.monotonic() - self.started_at > self.deadline_seconds:
            self._stop("deadline")

    def before_model_call(self, estimated_input_tokens: int) -> None:
        self.check_deadline()
        if self.model_calls >= self.max_model_calls:
            self._stop("model_call_limit")
        if self.input_tokens + estimated_input_tokens > self.max_input_tokens:
            self._stop("input_token_limit")
        if self.output_tokens >= self.max_output_tokens:
            self._stop("output_token_limit")
        self.model_calls += 1

    def add_tokens(self, input_tokens: int, output_tokens: int) -> None:
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens

    def before_tool_call(self) -> None:
        self.check_deadline()
        if self.tool_calls >= self.max_tool_calls:
            self._stop("tool_call_limit")
        self.tool_calls += 1

    def snapshot(self) -> dict:
        used = asdict(self)
        used.pop("started_at")
        return used


_BUDGET: ContextVar[InvestigationBudget | None] = ContextVar("argus_investigation_budget", default=None)


def current_budget() -> InvestigationBudget | None:
    return _BUDGET.get()


@contextmanager
def use_budget(budget: InvestigationBudget | None = None):
    budget = budget or InvestigationBudget()
    token = _BUDGET.set(budget)
    try:
        yield budget
    finally:
        _BUDGET.reset(token)
