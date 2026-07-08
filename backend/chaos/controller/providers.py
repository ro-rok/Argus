"""M8.4: builds the real M8.3 observability providers for the chaos
controller's own signal detection, without importing anything from
`app.agent.*` or `app.api.*` (see test_chaos_controller_isolation.py -- the
controller must never be able to invoke the production agent).

Deliberately duplicates (does not import) the small provider-selection
pattern `app.agent.investigation.tools.build_metrics_provider()`/
`build_log_provider()` already establishes: same env var names
(METRICS_PROVIDER/LOG_PROVIDER/PROMETHEUS_URL/TESTBED_LOG_SOURCE), same
default ("mock" for both, zero external calls unless explicitly
configured), same registry-of-classes shape. `app.providers.observability.*`
itself is a neutral, chaos-agnostic leaf package (see
test_observability_provider_isolation.py), so importing it here creates a
one-directional edge (chaos -> app.providers.observability) that never
closes a cycle back through `app/`.
"""

from __future__ import annotations

import os

from app.providers.observability.logs.base import LogProvider
from app.providers.observability.logs.mock import MockLogProvider
from app.providers.observability.logs.structured import StructuredLogProvider
from app.providers.observability.metrics.base import MetricsProvider
from app.providers.observability.metrics.mock import MockMetricsProvider
from app.providers.observability.metrics.prometheus import PrometheusMetricsProvider

METRICS_PROVIDER_REGISTRY: dict[str, type] = {
    "mock": MockMetricsProvider,
    "prometheus": PrometheusMetricsProvider,
}
LOG_PROVIDER_REGISTRY: dict[str, type] = {
    "mock": MockLogProvider,
    "structured": StructuredLogProvider,
}


def build_metrics_provider(
    *, provider_name: str | None = None, prometheus_url: str | None = None
) -> MetricsProvider:
    name = provider_name if provider_name is not None else os.getenv("METRICS_PROVIDER", "mock")
    provider_cls = METRICS_PROVIDER_REGISTRY.get(name)
    if provider_cls is None:
        raise ValueError(f"Unsupported METRICS_PROVIDER: {name!r}")
    if name == "prometheus":
        url = prometheus_url if prometheus_url is not None else os.getenv("PROMETHEUS_URL", "http://localhost:9090")
        return provider_cls(base_url=url)
    return provider_cls()


def build_log_provider(*, provider_name: str | None = None, log_source: str | None = None) -> LogProvider:
    name = provider_name if provider_name is not None else os.getenv("LOG_PROVIDER", "mock")
    provider_cls = LOG_PROVIDER_REGISTRY.get(name)
    if provider_cls is None:
        raise ValueError(f"Unsupported LOG_PROVIDER: {name!r}")
    if name == "structured":
        source = log_source if log_source is not None else os.getenv("TESTBED_LOG_SOURCE", "testbed")
        return provider_cls(log_source=source)
    return provider_cls()
