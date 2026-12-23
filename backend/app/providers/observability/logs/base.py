"""M8.3: typed LogProvider protocol + normalized result contract.

Mirrors metrics/base.py's shape. Providers never construct an evidence ID
(built exclusively by app.agent.investigation.evidence_identity.
build_tool_evidence_id(), called only from
app.agent.investigation.nodes.gather_evidence_node) and never import
anything from app.agent.investigation.{evidence_identity, causal_grounding,
causal_schemas} or the chaos package -- see
backend/tests/test_observability_provider_isolation.py.

Timestamps throughout this package are naive datetimes representing UTC --
the M8.2 testbed's structured JSON logs (testbed/common/observability.py)
record `logging.Formatter.formatTime()` output, which uses the container's
local clock (UTC by default for the `python:3.12.4-slim` base image) with
no timezone suffix. Comparing a naive "now" against naive recorded
timestamps avoids a tz-aware/naive mismatch without needing every log line
to carry an explicit offset.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

DEFAULT_LOG_RESULT_LIMIT = 50


class LogProviderError(Exception):
    """Base class for every real LogProvider failure. MockLogProvider never
    raises this."""


class LogProviderTimeoutError(LogProviderError):
    """The provider's backend did not respond within the configured timeout."""


class LogProviderCommandError(LogProviderError):
    """The provider's underlying command/backend could not be invoked or
    exited with a failure status."""


class LogProviderMalformedResponseError(LogProviderError):
    """The provider's backend returned output that could not be parsed into
    the expected structured shape."""


@dataclass(frozen=True)
class LogEntry:
    timestamp: str  # ISO-8601-ish string, exactly as recorded by the source
    service: str
    message: str
    request_id: str | None = None
    level: str | None = None


@dataclass(frozen=True)
class LogQueryResult:
    """Normalized log search result, identical in shape regardless of which
    provider produced it (see test_observability_log_provider.py's
    mock/real typed-shape parity test)."""

    service: str
    query: str
    window_minutes: int
    entries: tuple[LogEntry, ...]
    provider_source: str
    query_provenance: dict = field(default_factory=dict)
    #: How many lines matched before the result limit. `None` means the
    #: provider returns everything it matched.
    total_match_count: int | None = None
    #: Field names and values seen in the window, offered when nothing matched.
    hints: dict = field(default_factory=dict)

    @property
    def match_count(self) -> int:
        return len(self.entries) if self.total_match_count is None else self.total_match_count


class LogProvider(Protocol):
    def search_logs(
        self,
        *,
        service: str,
        query: str,
        start_time: datetime,
        end_time: datetime,
        request_id: str | None = None,
        limit: int = DEFAULT_LOG_RESULT_LIMIT,
    ) -> LogQueryResult: ...


def to_tool_result_dict(result: LogQueryResult) -> dict:
    """The one place that converts a LogQueryResult into the exact
    LLM-visible dict shape `search_logs` has always returned
    (service/query/window_minutes/match_count/log_lines), plus two additive
    provenance keys. Used identically by every provider so the mock and any
    real provider produce byte-identical key sets."""
    return {
        "service": result.service,
        "query": result.query,
        "window_minutes": result.window_minutes,
        "match_count": result.match_count,
        "returned_count": len(result.entries),
        "truncated": result.match_count > len(result.entries),
        "log_lines": [entry.message for entry in result.entries],
        "hints": result.hints,
        "provider_source": result.provider_source,
        "query_provenance": result.query_provenance,
    }
