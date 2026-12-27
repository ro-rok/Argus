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

M8.3.1: build_metrics_provider()/build_log_provider() select a provider
class via an explicit registry (METRICS_PROVIDER_REGISTRY/
LOG_PROVIDER_REGISTRY) instead of an if/elif chain, so adding a future
provider (M8.4+) is a registry entry, not a new branch. Constructor
kwargs that are specific to one provider (PrometheusMetricsProvider's
base_url, StructuredLogProvider's log_source) are looked up from a small
companion kwargs-builder mapping, keyed the same way -- mock providers
need no special config and simply aren't listed there. Behavior (default
"mock", unsupported-name error message) is unchanged from the prior
if/elif implementation.

SIMULATED_INFRA_STATE/reset_simulated_infra_state() now live in
app.providers.observability.metrics.mock (the mock's own simulated
rollback state) and are re-exported here unchanged so existing importers
(app.agent.investigation.nodes, backend/tests) keep working against the
same dict object without any change.

list_recent_deploys is untouched -- no real provider exists for it yet,
out of scope for M8.3.

M8.10: search_logs's @tool description now also carries the
ARGUS_TOOL_QUERY_CONTRACT_V2 query-syntax contract (see
app.agent.investigation.tool_query_contract), so the query-generating LLM
sees search_logs's case-insensitive-literal-substring semantics directly on
the tool schema. This changes ONLY the description string passed to
@tool -- query_metrics/list_recent_deploys, the function bodies, argument
signatures, and StructuredLogProvider.search_logs()'s own matching
behavior are all unchanged. Deterministic pre-invocation validation of the
generated query argument lives in app.agent.investigation.nodes.
gather_evidence_node, immediately before TOOLS_BY_NAME[...].invoke(...) --
not in this module, which never rejects a call itself.
"""

from datetime import datetime, timedelta, timezone

from langchain_core.tools import tool

from app.agent.investigation.run_context import current_run_context
from app.agent.investigation.tool_query_contract import SEARCH_LOGS_QUERY_CONTRACT_TEXT
from app.core.config import get_settings
from app.domain.metrics import infer_metric_semantic
from app.providers.observability.logs.base import to_tool_result_dict as _log_result_to_dict
from app.providers.observability.logs.mock import MockLogProvider
from app.providers.observability.logs.recent import RecentStructuredLogProvider
from app.providers.observability.metrics.base import to_tool_result_dict as _metric_result_to_dict
from app.providers.observability.metrics.mock import (
    SIMULATED_INFRA_STATE,
    MockMetricsProvider,
    reset_simulated_infra_state,
)
from app.providers.observability.metrics.prometheus import PrometheusMetricsProvider

__all__ = [
    "LOG_PROVIDER_REGISTRY",
    "METRICS_PROVIDER_REGISTRY",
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

# Provider name -> class. Adding a future provider (M8.4+) is a new entry
# here (plus a kwargs-builder entry below if it needs provider-specific
# construction args), never a new if/elif branch.
METRICS_PROVIDER_REGISTRY: dict[str, type] = {
    "mock": MockMetricsProvider,
    "prometheus": PrometheusMetricsProvider,
}
LOG_PROVIDER_REGISTRY: dict[str, type] = {
    "mock": MockLogProvider,
    "structured": RecentStructuredLogProvider,
}

# Provider name -> (settings) -> constructor kwargs, for the providers that
# need one. Mock providers take no special external config and are simply
# absent here -- constructed with no arguments.
_METRICS_PROVIDER_KWARGS = {
    "prometheus": lambda settings: {"base_url": settings.prometheus_url},
}
_LOG_PROVIDER_KWARGS = {
    "structured": lambda settings: {"log_source": settings.testbed_log_source},
}


def build_metrics_provider():
    context = current_run_context()
    if context is not None and context.metrics_provider is not None:
        return context.metrics_provider
    settings = get_settings()
    provider_cls = METRICS_PROVIDER_REGISTRY.get(settings.metrics_provider)
    if provider_cls is None:
        raise ValueError(f"Unsupported METRICS_PROVIDER: {settings.metrics_provider!r}")
    kwargs_fn = _METRICS_PROVIDER_KWARGS.get(settings.metrics_provider)
    return provider_cls(**(kwargs_fn(settings) if kwargs_fn else {}))


def build_log_provider():
    context = current_run_context()
    if context is not None and context.log_provider is not None:
        return context.log_provider
    settings = get_settings()
    provider_cls = LOG_PROVIDER_REGISTRY.get(settings.log_provider)
    if provider_cls is None:
        raise ValueError(f"Unsupported LOG_PROVIDER: {settings.log_provider!r}")
    kwargs_fn = _LOG_PROVIDER_KWARGS.get(settings.log_provider)
    return provider_cls(**(kwargs_fn(settings) if kwargs_fn else {}))


def _utcnow_naive() -> datetime:
    """Naive UTC now -- see app/providers/observability/logs/base.py's
    docstring for why log timestamps are compared as naive UTC throughout
    this module rather than tz-aware."""
    context = current_run_context()
    if context is not None and context.as_of is not None:
        return context.as_of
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


#: The metric semantics a real provider can answer, advertised to the model so
#: it does not have to guess names that can only fail.
QUERY_METRICS_CONTRACT_TEXT = (
    "query_metrics supports exactly four metric names: error_rate (percent of requests that failed), "
    "latency (milliseconds), error_count (failed requests in the window) and utilization (percent of the "
    "service's CPU limit). Any other name fails on real telemetry. Not every service reports every metric. "
    "A baseline, when reported, covers the time before the window, so use a short window (1 to 5 minutes) "
    "to compare the alert period with what came before."
)


@tool(description=f"Query a recent service metric.\n\n{QUERY_METRICS_CONTRACT_TEXT}")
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


#: Vocabulary of the testbed's structured logs, so queries can use real terms.
SEARCH_LOGS_VOCABULARY_TEXT = (
    "Log lines are structured, with fields level, message, event, status_code, path, dependency and error. "
    "The message is a short event name such as http_request or dependency_call, not a sentence. Results "
    "report match_count (all matches), returned_count and truncated; the newest matches are returned. A "
    "search that matches nothing returns hints listing the values present, and is not evidence of a failure."
)


@tool(description=f"Search recent service logs.\n\n{SEARCH_LOGS_QUERY_CONTRACT_TEXT}\n{SEARCH_LOGS_VOCABULARY_TEXT}")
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
    context = current_run_context()
    if context is not None and context.deploys is not None:
        return context.deploys(service, hours_back)
    return {"service": service, "window_hours": hours_back, "deploys": _DEPLOY_HISTORY.get(service, [])}


TOOLS = [query_metrics, search_logs, list_recent_deploys]
TOOLS_BY_NAME = {tool_.name: tool_ for tool_ in TOOLS}
