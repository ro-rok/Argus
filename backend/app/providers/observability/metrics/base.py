"""M8.3: typed MetricsProvider protocol + normalized result contract.

Mirrors the existing app.repositories.knowledge.KnowledgeRepository Protocol
+ factory-singleton pattern (Mongo vs. in-memory), applied here to real vs.
mock observability backends.

A provider's only job is to answer "what is this metric's value right now,
in canonical units" for one of the four semantics app/domain/metrics.py
(M6) already defines (error_rate, latency, utilization, error_count) --
CANONICAL_UNIT_BY_SEMANTIC and to_canonical() are reused here, not
re-derived, so unit conversion stays governed by exactly one table.

Providers never construct an evidence ID (`incident:<id>:tool:<name>:
obs-<n>` is built exclusively by
app.agent.investigation.evidence_identity.build_tool_evidence_id(), called
only from app.agent.investigation.nodes.gather_evidence_node) and never
import anything from app.agent.investigation.{evidence_identity,
causal_grounding, causal_schemas} or the chaos package -- see
backend/tests/test_observability_provider_isolation.py.
"""

from dataclasses import dataclass, field
from typing import Protocol


class MetricProviderError(Exception):
    """Base class for every real MetricsProvider failure. MockMetricsProvider
    never raises this -- it preserves the pre-M8.3 mock behavior of always
    returning a value, even for an unrecognized metric name."""


class UnsupportedMetricSemanticError(MetricProviderError, ValueError):
    """Raised when a real provider is asked for a metric_semantic outside
    the four currently supported canonical semantics (error_rate, latency,
    utilization, error_count)."""


class MetricProviderTimeoutError(MetricProviderError):
    """The provider's backend did not respond within the configured timeout."""


class MetricProviderHTTPError(MetricProviderError):
    """The provider's backend returned a non-2xx response or the request
    otherwise failed at the transport level."""


class MetricProviderMalformedResponseError(MetricProviderError):
    """The provider's backend returned a response that could not be parsed
    into the expected shape (invalid JSON, missing fields, wrong result
    type, non-numeric sample value, etc.)."""


class MetricProviderEmptyResultError(MetricProviderError):
    """The query was well-formed but no data was returned (e.g. the metric
    is not currently being emitted for this service)."""


class MetricProviderAmbiguousSeriesError(MetricProviderError):
    """The query returned more than one time series where exactly one
    scalar value was expected -- returning an arbitrary one would silently
    pick a value the caller never asked for."""


@dataclass(frozen=True)
class MetricQueryResult:
    """Normalized metric observation, identical in shape regardless of
    which provider produced it (see test_observability_metrics_provider.py's
    mock/real typed-shape parity test)."""

    service: str
    metric_name: str
    metric_semantic: str | None
    unit: str
    value: float
    window_minutes: int
    provider_source: str
    # `baseline` only has meaning for the mock's synthetic pre-incident
    # value -- a real provider has no such concept and always leaves this
    # None. Downstream code (app.domain.recovery) never reads it; it exists
    # purely so the mock's historical dict shape can be reconstructed
    # without giving MetricQueryResult two incompatible meanings for `value`.
    baseline: float | None = None
    query_provenance: dict = field(default_factory=dict)


class MetricsProvider(Protocol):
    def query_metric(
        self,
        *,
        service: str,
        metric_name: str,
        metric_semantic: str | None,
        window_minutes: int,
    ) -> MetricQueryResult: ...


def to_tool_result_dict(result: MetricQueryResult) -> dict:
    """The one place that converts a MetricQueryResult into the exact
    LLM-visible dict shape `query_metrics` has always returned
    (service/metric/metric_semantic/window_minutes/baseline/current/unit),
    plus two additive provenance keys. Used identically by every provider so
    the mock and any real provider produce byte-identical key sets."""
    return {
        "service": result.service,
        "metric": result.metric_name,
        "metric_semantic": result.metric_semantic,
        "window_minutes": result.window_minutes,
        "baseline": result.baseline,
        "current": result.value,
        "unit": result.unit,
        "provider_source": result.provider_source,
        "query_provenance": result.query_provenance,
    }
