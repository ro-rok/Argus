"""Per-run overrides for one investigation.

The agent's tools are module-level functions, so an investigation that reads a
stored experiment (rather than live infrastructure) passes its providers, its
"now" and its knowledge restrictions through a `ContextVar`. LangGraph copies
the context into node execution, and two concurrent runs never see each other's
values.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RunContext:
    log_provider: object | None = None
    metrics_provider: object | None = None
    deploys: Callable[[str, int], dict] | None = None
    #: Naive UTC. The tools treat this as "now", so nothing later is visible.
    as_of: datetime | None = None
    static_knowledge_only: bool = False
    #: Unaggregated recorded telemetry, for the gated investigation's baseline
    #: comparisons. `None` with live providers.
    telemetry: object | None = None


_CONTEXT: ContextVar[RunContext | None] = ContextVar("argus_run_context", default=None)


def current_run_context() -> RunContext | None:
    return _CONTEXT.get()


@contextmanager
def use_run_context(context: RunContext):
    token = _CONTEXT.set(context)
    try:
        yield context
    finally:
        _CONTEXT.reset(token)
