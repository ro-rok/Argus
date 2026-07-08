"""M8.3: PrometheusMetricsProvider -- queries the real Prometheus instance
deployed by the M8.2 chaos testbed (testbed/docker-compose.yml,
testbed/prometheus/prometheus.yml) via its HTTP instant-query API
(`GET /api/v1/query`).

Only the four canonical metric semantics app/domain/metrics.py (M6) already
defines are supported (error_rate, latency, utilization, error_count) --
anything else raises UnsupportedMetricSemanticError explicitly rather than
guessing. Each PromQL template is written against the M8.2 testbed's own
metric names (http_requests_total, http_request_errors_total,
http_request_duration_seconds, dependency_requests_total,
dependency_errors_total, dependency_duration_seconds -- see
testbed/common/observability.py) and produces a known native unit (a 0..1
ratio for error_rate, seconds for latency, a raw count for error_count).
That native (semantic, unit) pair is always one already present in
app.domain.metrics's own `_UNIT_CONVERSIONS` table, so the deterministic
conversion to canonical units (percent / milliseconds / count) reuses
`to_canonical()` rather than re-deriving factors here.

This provider never constructs an evidence ID and never imports anything
from app.agent.investigation.{evidence_identity, causal_grounding,
causal_schemas} or the chaos package -- see
backend/tests/test_observability_provider_isolation.py.
"""

import math

import httpx

from app.domain.metrics import CANONICAL_UNIT_BY_SEMANTIC, to_canonical
from app.providers.observability.metrics.base import (
    MetricProviderAmbiguousSeriesError,
    MetricProviderEmptyResultError,
    MetricProviderHTTPError,
    MetricProviderMalformedResponseError,
    MetricProviderTimeoutError,
    MetricQueryResult,
    UnsupportedMetricSemanticError,
)

DEFAULT_TIMEOUT_SECONDS = 5.0

# (PromQL template, native unit before canonical conversion). {service} and
# {window} are substituted via str.format(); label-matcher braces are
# doubled ({{...}}) to survive that substitution literally.
_PROMQL_TEMPLATES: dict[str, tuple[str, str]] = {
    "error_rate": (
        'sum(rate(http_request_errors_total{{service="{service}"}}[{window}]))'
        ' / sum(rate(http_requests_total{{service="{service}"}}[{window}]))',
        "ratio",
    ),
    "latency": (
        'sum(rate(http_request_duration_seconds_sum{{service="{service}"}}[{window}]))'
        ' / sum(rate(http_request_duration_seconds_count{{service="{service}"}}[{window}]))',
        "seconds",
    ),
    "error_count": (
        'sum(increase(http_request_errors_total{{service="{service}"}}[{window}]))',
        "count",
    ),
    # The M8.2 testbed exposes no CPU/connection-pool gauge (no cAdvisor, no
    # fault injection yet) -- this template is deliberately honest about
    # that rather than fabricating a signal: a live query against the real
    # stack legitimately raises MetricProviderEmptyResultError.
    "utilization": (
        'avg(utilization_percent{{service="{service}"}})',
        "percent",
    ),
}


class PrometheusMetricsProvider:
    def __init__(
        self,
        *,
        base_url: str,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        http_client: httpx.Client | None = None,
    ):
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        # Injectable for tests; a fresh short-lived httpx.Client is used
        # per-call otherwise (no persistent connection pool needed at this
        # call volume).
        self._http_client = http_client

    def query_metric(
        self,
        *,
        service: str,
        metric_name: str,
        metric_semantic: str | None,
        window_minutes: int,
    ) -> MetricQueryResult:
        if metric_semantic not in CANONICAL_UNIT_BY_SEMANTIC:
            raise UnsupportedMetricSemanticError(
                f"Prometheus provider does not support metric_semantic={metric_semantic!r} "
                f"(inferred from metric_name={metric_name!r}); supported: {sorted(CANONICAL_UNIT_BY_SEMANTIC)}"
            )
        promql_template, native_unit = _PROMQL_TEMPLATES[metric_semantic]
        window = f"{max(1, window_minutes)}m"
        promql = promql_template.format(service=service, window=window)

        payload = self._query_instant(promql)
        raw_value = self._extract_scalar_value(payload, promql=promql)

        canonical = to_canonical(metric_semantic, native_unit, raw_value)
        if canonical is None:
            # Unreachable given the fixed, known-good (semantic, native_unit)
            # pairs above -- fail closed instead of propagating a raw,
            # non-canonical value if that invariant is ever broken.
            raise MetricProviderMalformedResponseError(
                f"could not canonicalize metric_semantic={metric_semantic!r} unit={native_unit!r}"
            )
        canonical_unit, canonical_value = canonical

        return MetricQueryResult(
            service=service,
            metric_name=metric_name,
            metric_semantic=metric_semantic,
            unit=canonical_unit,
            value=canonical_value,
            window_minutes=window_minutes,
            baseline=None,
            provider_source="prometheus",
            query_provenance={
                "promql": promql,
                "prometheus_url": self._base_url,
                "native_unit": native_unit,
            },
        )

    def _query_instant(self, promql: str) -> dict:
        client = self._http_client
        owns_client = client is None
        if owns_client:
            client = httpx.Client(timeout=self._timeout_seconds)
        try:
            try:
                response = client.get(f"{self._base_url}/api/v1/query", params={"query": promql})
            except httpx.TimeoutException as exc:
                raise MetricProviderTimeoutError(
                    f"Prometheus query timed out after {self._timeout_seconds}s"
                ) from exc
            except httpx.HTTPError as exc:
                # Deliberately excludes the exception's own str() -- some
                # httpx transport errors echo the full request URL (which
                # could carry auth in query params in other deployments).
                raise MetricProviderHTTPError(
                    f"Prometheus request failed: {type(exc).__name__}"
                ) from exc

            if response.status_code != 200:
                raise MetricProviderHTTPError(f"Prometheus returned HTTP {response.status_code}")

            try:
                return response.json()
            except ValueError as exc:
                raise MetricProviderMalformedResponseError("Prometheus response was not valid JSON") from exc
        finally:
            if owns_client:
                client.close()

    @staticmethod
    def _extract_scalar_value(payload, *, promql: str) -> float:
        if not isinstance(payload, dict) or payload.get("status") != "success":
            raise MetricProviderMalformedResponseError(f"unexpected Prometheus response shape for query={promql!r}")
        data = payload.get("data")
        if not isinstance(data, dict) or data.get("resultType") != "vector":
            raise MetricProviderMalformedResponseError(f"unexpected Prometheus resultType for query={promql!r}")
        result = data.get("result")
        if not isinstance(result, list):
            raise MetricProviderMalformedResponseError(f"missing result list for query={promql!r}")
        if len(result) == 0:
            raise MetricProviderEmptyResultError(f"no data returned for query={promql!r}")
        if len(result) > 1:
            raise MetricProviderAmbiguousSeriesError(
                f"{len(result)} series returned for query={promql!r}, expected exactly 1"
            )
        sample = result[0]
        try:
            _timestamp, value_str = sample["value"]
            value = float(value_str)
        except (KeyError, TypeError, ValueError) as exc:
            raise MetricProviderMalformedResponseError(f"malformed sample value for query={promql!r}") from exc
        if math.isnan(value):
            # A 0/0 division (e.g. error_rate with zero requests in the
            # window) is a real, well-formed Prometheus "NaN" sample --
            # treated as "no meaningful data" rather than silently handed
            # downstream, where NaN comparisons are always False and would
            # corrupt a recovery/threshold check without ever raising.
            raise MetricProviderEmptyResultError(f"query={promql!r} returned NaN (no meaningful data)")
        return value
