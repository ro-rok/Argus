"""M8.3: query_metrics/search_logs now delegate to a MetricsProvider/
LogProvider selected via Settings.metrics_provider/log_provider
(METRICS_PROVIDER/LOG_PROVIDER env vars, default "mock" for both) instead of
containing the mock random-generation/keyword-matching logic directly --
see app/providers/observability/. The @tool name, argument signature, and
historical dict-key shape (service/metric/metric_semantic/window_minutes/
baseline/current/unit for query_metrics; service/query/window_minutes/
match_count/log_lines for search_logs) are unchanged; provider_source and
query_provenance are the only additive keys, present under every provider
so the LLM-visible shape never depends on which one is active.

SIMULATED_INFRA_STATE/reset_simulated_infra_state() now live in
app.providers.observability.metrics.mock (the mock's own simulated
rollback state) and are re-exported here unchanged so existing importers
(app.agent.investigation.nodes, backend/tests) keep working against the
same dict object without any change.

list_recent_deploys is untouched -- no real provider exists for it yet,
out of scope for M8.3.
"""

from datetime import datetime, timedelta, timezone

from langchain_core.tools import tool

from app.core.config import get_settings
from app.domain.metrics import infer_metric_semantic
from app.providers.observability.logs.base import to_tool_result_dict as _log_result_to_dict
from app.providers.observability.logs.mock import MockLogProvider
from app.providers.observability.logs.structured import StructuredLogProvider
from app.providers.observability.metrics.base import to_tool_result_dict as _metric_result_to_dict
from app.providers.observability.metrics.mock import (
    SIMULATED_INFRA_STATE,
    MockMetricsProvider,
    reset_simulated_infra_state,
)
from app.providers.observability.metrics.prometheus import PrometheusMetricsProvider

__all__ = [
    "SIMULATED_INFRA_STATE",
    "TOOLS",
    "TOOLS_BY_NAME",
    "build_log_provider",
    "build_metrics_provider",
    "list_recent_deploys",
    "query_metrics",
    "reset_simulated_infra_state",
    "search_logs",
]


def build_metrics_provider():
    settings = get_settings()
    if settings.metrics_provider == "prometheus":
        return PrometheusMetricsProvider(base_url=settings.prometheus_url)
    if settings.metrics_provider == "mock":
        return MockMetricsProvider()
    raise ValueError(f"Unsupported METRICS_PROVIDER: {settings.metrics_provider!r}")


def build_log_provider():
    settings = get_settings()
    if settings.log_provider == "structured":
        return StructuredLogProvider(log_source=settings.testbed_log_source)
    if settings.log_provider == "mock":
        return MockLogProvider()
    raise ValueError(f"Unsupported LOG_PROVIDER: {settings.log_provider!r}")


def _utcnow_naive() -> datetime:
    """Naive UTC now -- see app/providers/observability/logs/base.py's
    docstring for why log timestamps are compared as naive UTC throughout
    this module rather than tz-aware."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


_DEPLOY_HISTORY = {
    "checkout-service": [
        {"version": "v2.14.0", "timestamp_utc": "2026-07-03T09:40:00Z", "author": "priya.n", "commit_message": "refactor(checkout): promo-code lookup migrated to new cache layer"},
        {"version": "v2.13.4", "timestamp_utc": "2026-07-01T16:05:00Z", "author": "devon.k", "commit_message": "fix(checkout): retry logic for cart-service timeouts"},
    ],
    "payment-service": [{"version": "v5.2.1", "timestamp_utc": "2026-07-02T11:20:00Z", "author": "mateo.r", "commit_message": "chore(payment): bump PayFlow SDK to 3.8.0"}],
    "cart-service": [{"version": "v3.9.0", "timestamp_utc": "2026-06-29T08:15:00Z", "author": "priya.n", "commit_message": "feat(cart): flash-sale inventory reservation flow"}],
    "shipping-service": [{"version": "v1.7.2", "timestamp_utc": "2026-07-03T09:15:00Z", "author": "devon.k", "commit_message": "chore(shipping): tune ShipRight client timeouts and log verbosity"}],
    "product-catalog-service": [{"version": "v4.1.0", "timestamp_utc": "2026-06-30T13:45:00Z", "author": "mateo.r", "commit_message": "feat(catalog): schema migration for variant pricing"}],
}


@tool
def query_metrics(service: str, metric: str, minutes_back: int = 30) -> dict:
    """Query a recent service metric."""
    provider = build_metrics_provider()
    metric_semantic = infer_metric_semantic(metric)
    result = provider.query_metric(
        service=service,
        metric_name=metric,
        metric_semantic=metric_semantic,
        window_minutes=minutes_back,
    )
    return _metric_result_to_dict(result)


@tool
def search_logs(service: str, query: str, minutes_back: int = 30) -> dict:
    """Search recent service logs."""
    provider = build_log_provider()
    end_time = _utcnow_naive()
    start_time = end_time - timedelta(minutes=minutes_back)
    result = provider.search_logs(service=service, query=query, start_time=start_time, end_time=end_time)
    return _log_result_to_dict(result)


@tool
def list_recent_deploys(service: str, hours_back: int = 6) -> dict:
    """List recent deploys for a service."""
    return {"service": service, "window_hours": hours_back, "deploys": _DEPLOY_HISTORY.get(service, [])}


TOOLS = [query_metrics, search_logs, list_recent_deploys]
TOOLS_BY_NAME = {tool_.name: tool_ for tool_ in TOOLS}
