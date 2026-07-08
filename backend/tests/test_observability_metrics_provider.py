"""M8.3 offline contract tests for the metrics-provider boundary
(app/providers/observability/metrics/). No live provider or infrastructure
is used anywhere in this file -- Prometheus HTTP responses are entirely
faked via an injected http_client, matching M7/M8.1's "mocked HTTP
responses for default tests" convention.
"""

import httpx
import pytest

from app.agent.investigation import tools as tools_module
from app.core.config import Settings
from app.providers.observability.metrics.base import (
    MetricProviderAmbiguousSeriesError,
    MetricProviderEmptyResultError,
    MetricProviderHTTPError,
    MetricProviderMalformedResponseError,
    MetricProviderTimeoutError,
    UnsupportedMetricSemanticError,
    to_tool_result_dict,
)
from app.providers.observability.metrics.mock import MockMetricsProvider
from app.providers.observability.metrics.prometheus import PrometheusMetricsProvider


class _FakeResponse:
    def __init__(self, *, status_code=200, json_body=None, raise_on_json=False):
        self.status_code = status_code
        self._json_body = json_body
        self._raise_on_json = raise_on_json

    def json(self):
        if self._raise_on_json:
            raise ValueError("not json")
        return self._json_body


class _FakeHttpClient:
    """Stands in for httpx.Client -- returns or raises a canned outcome and
    records every request, so these tests never touch a real network."""

    def __init__(self, outcome):
        self._outcome = outcome
        self.requests = []

    def get(self, url, params=None):
        self.requests.append((url, params))
        if isinstance(self._outcome, BaseException):
            raise self._outcome
        return self._outcome

    def close(self):
        pass


def _vector_payload(value):
    return {
        "status": "success",
        "data": {"resultType": "vector", "result": [{"metric": {}, "value": [1720000000, str(value)]}]},
    }


# ---------------------------------------------------------------------------
# Prometheus success + deterministic unit conversion
# ---------------------------------------------------------------------------


def test_prometheus_success_error_rate_ratio_to_percent_conversion():
    fake_client = _FakeHttpClient(_FakeResponse(json_body=_vector_payload(0.234)))
    provider = PrometheusMetricsProvider(base_url="http://localhost:9090", http_client=fake_client)

    result = provider.query_metric(
        service="checkout-service", metric_name="5xx_error_rate", metric_semantic="error_rate", window_minutes=5
    )

    assert result.unit == "percent"
    assert result.value == pytest.approx(23.4)
    assert result.provider_source == "prometheus"
    assert result.metric_semantic == "error_rate"
    assert "promql" in result.query_provenance
    assert fake_client.requests[0][0] == "http://localhost:9090/api/v1/query"


def test_prometheus_success_latency_seconds_to_milliseconds_conversion():
    fake_client = _FakeHttpClient(_FakeResponse(json_body=_vector_payload(0.323)))
    provider = PrometheusMetricsProvider(base_url="http://localhost:9090", http_client=fake_client)

    result = provider.query_metric(
        service="checkout-service", metric_name="p95_latency", metric_semantic="latency", window_minutes=5
    )

    assert result.unit == "milliseconds"
    assert result.value == pytest.approx(323.0)


def test_prometheus_success_error_count_passthrough():
    fake_client = _FakeHttpClient(_FakeResponse(json_body=_vector_payload(7)))
    provider = PrometheusMetricsProvider(base_url="http://localhost:9090", http_client=fake_client)

    result = provider.query_metric(
        service="cart-service", metric_name="log_match_count", metric_semantic="error_count", window_minutes=10
    )

    assert result.unit == "count"
    assert result.value == 7.0


# ---------------------------------------------------------------------------
# Failure modes
# ---------------------------------------------------------------------------


def test_prometheus_timeout_raises_typed_error():
    fake_client = _FakeHttpClient(httpx.TimeoutException("timed out"))
    provider = PrometheusMetricsProvider(base_url="http://localhost:9090", http_client=fake_client)

    with pytest.raises(MetricProviderTimeoutError):
        provider.query_metric(service="checkout-service", metric_name="error_rate", metric_semantic="error_rate", window_minutes=5)


def test_prometheus_http_failure_status_code_raises_typed_error():
    fake_client = _FakeHttpClient(_FakeResponse(status_code=503))
    provider = PrometheusMetricsProvider(base_url="http://localhost:9090", http_client=fake_client)

    with pytest.raises(MetricProviderHTTPError):
        provider.query_metric(service="checkout-service", metric_name="error_rate", metric_semantic="error_rate", window_minutes=5)


def test_prometheus_transport_error_raises_typed_error_without_leaking_url_credentials():
    fake_client = _FakeHttpClient(httpx.ConnectError("connection refused to http://user:s3cr3t@localhost:9090"))
    provider = PrometheusMetricsProvider(base_url="http://user:s3cr3t@localhost:9090", http_client=fake_client)

    with pytest.raises(MetricProviderHTTPError) as exc_info:
        provider.query_metric(service="checkout-service", metric_name="error_rate", metric_semantic="error_rate", window_minutes=5)
    assert "s3cr3t" not in str(exc_info.value)


def test_prometheus_malformed_json_raises_typed_error():
    fake_client = _FakeHttpClient(_FakeResponse(raise_on_json=True))
    provider = PrometheusMetricsProvider(base_url="http://localhost:9090", http_client=fake_client)

    with pytest.raises(MetricProviderMalformedResponseError):
        provider.query_metric(service="checkout-service", metric_name="error_rate", metric_semantic="error_rate", window_minutes=5)


def test_prometheus_malformed_shape_raises_typed_error():
    fake_client = _FakeHttpClient(_FakeResponse(json_body={"status": "error"}))
    provider = PrometheusMetricsProvider(base_url="http://localhost:9090", http_client=fake_client)

    with pytest.raises(MetricProviderMalformedResponseError):
        provider.query_metric(service="checkout-service", metric_name="error_rate", metric_semantic="error_rate", window_minutes=5)


def test_prometheus_empty_result_raises_typed_error():
    fake_client = _FakeHttpClient(
        _FakeResponse(json_body={"status": "success", "data": {"resultType": "vector", "result": []}})
    )
    provider = PrometheusMetricsProvider(base_url="http://localhost:9090", http_client=fake_client)

    with pytest.raises(MetricProviderEmptyResultError):
        provider.query_metric(
            service="product-catalog-service", metric_name="utilization", metric_semantic="utilization", window_minutes=5
        )


def test_prometheus_nan_value_treated_as_empty_result_not_propagated():
    """0/0 (e.g. error_rate with zero requests in the window) is a
    well-formed Prometheus 'NaN' sample -- must never silently reach a
    downstream comparison (NaN comparisons are always False in Python and
    would corrupt a recovery/threshold check without ever raising)."""
    fake_client = _FakeHttpClient(_FakeResponse(json_body=_vector_payload("NaN")))
    provider = PrometheusMetricsProvider(base_url="http://localhost:9090", http_client=fake_client)

    with pytest.raises(MetricProviderEmptyResultError):
        provider.query_metric(service="checkout-service", metric_name="error_rate", metric_semantic="error_rate", window_minutes=5)


def test_prometheus_multiple_series_ambiguity_raises_typed_error():
    payload = {
        "status": "success",
        "data": {
            "resultType": "vector",
            "result": [
                {"metric": {"pod": "a"}, "value": [1, "1"]},
                {"metric": {"pod": "b"}, "value": [1, "2"]},
            ],
        },
    }
    fake_client = _FakeHttpClient(_FakeResponse(json_body=payload))
    provider = PrometheusMetricsProvider(base_url="http://localhost:9090", http_client=fake_client)

    with pytest.raises(MetricProviderAmbiguousSeriesError):
        provider.query_metric(service="checkout-service", metric_name="error_rate", metric_semantic="error_rate", window_minutes=5)


def test_prometheus_unsupported_semantic_raises_explicitly_before_any_http_call():
    fake_client = _FakeHttpClient(RuntimeError("should never be called"))
    provider = PrometheusMetricsProvider(base_url="http://localhost:9090", http_client=fake_client)

    with pytest.raises(UnsupportedMetricSemanticError):
        provider.query_metric(service="checkout-service", metric_name="mystery_metric", metric_semantic=None, window_minutes=5)
    assert fake_client.requests == []

    with pytest.raises(UnsupportedMetricSemanticError):
        provider.query_metric(
            service="checkout-service", metric_name="queue_depth", metric_semantic="queue_depth", window_minutes=5
        )


# ---------------------------------------------------------------------------
# Mock preservation + mock/real typed-shape parity
# ---------------------------------------------------------------------------


def test_mock_provider_never_raises_for_unrecognized_metric_and_stays_permissive():
    provider = MockMetricsProvider()
    result = provider.query_metric(service="checkout-service", metric_name="mystery_metric", metric_semantic=None, window_minutes=30)
    assert result.metric_semantic is None
    assert result.provider_source == "mock"
    assert isinstance(result.value, (int, float))
    assert isinstance(result.baseline, (int, float))


def test_mock_provider_is_deterministic_within_a_process_for_same_inputs():
    provider = MockMetricsProvider()
    first = provider.query_metric(service="checkout-service", metric_name="5xx_error_rate", metric_semantic="error_rate", window_minutes=15)
    second = provider.query_metric(service="checkout-service", metric_name="5xx_error_rate", metric_semantic="error_rate", window_minutes=15)
    assert first.value == second.value
    assert first.baseline == second.baseline


def test_mock_and_prometheus_result_dict_shape_parity():
    mock_result = MockMetricsProvider().query_metric(
        service="checkout-service", metric_name="5xx_error_rate", metric_semantic="error_rate", window_minutes=15
    )
    fake_client = _FakeHttpClient(_FakeResponse(json_body=_vector_payload(0.1)))
    real_result = PrometheusMetricsProvider(base_url="http://localhost:9090", http_client=fake_client).query_metric(
        service="checkout-service", metric_name="5xx_error_rate", metric_semantic="error_rate", window_minutes=15
    )

    mock_dict = to_tool_result_dict(mock_result)
    real_dict = to_tool_result_dict(real_result)
    assert set(mock_dict.keys()) == set(real_dict.keys())
    assert mock_dict["provider_source"] == "mock"
    assert real_dict["provider_source"] == "prometheus"
    assert mock_dict["baseline"] is not None
    assert real_dict["baseline"] is None


# ---------------------------------------------------------------------------
# Provider selection
# ---------------------------------------------------------------------------


def test_build_metrics_provider_selects_mock_by_default(monkeypatch):
    monkeypatch.setattr(tools_module, "get_settings", lambda: Settings(metrics_provider="mock"))
    assert isinstance(tools_module.build_metrics_provider(), MockMetricsProvider)


def test_build_metrics_provider_selects_prometheus(monkeypatch):
    monkeypatch.setattr(
        tools_module, "get_settings", lambda: Settings(metrics_provider="prometheus", prometheus_url="http://example:9090")
    )
    provider = tools_module.build_metrics_provider()
    assert isinstance(provider, PrometheusMetricsProvider)


def test_build_metrics_provider_rejects_unknown_value(monkeypatch):
    monkeypatch.setattr(tools_module, "get_settings", lambda: Settings(metrics_provider="carbon-copy"))
    with pytest.raises(ValueError, match="Unsupported METRICS_PROVIDER"):
        tools_module.build_metrics_provider()


# ---------------------------------------------------------------------------
# M8.3.1: explicit registry (not an if/elif chain)
# ---------------------------------------------------------------------------


def test_metrics_provider_registry_contains_expected_providers():
    assert tools_module.METRICS_PROVIDER_REGISTRY == {
        "mock": MockMetricsProvider,
        "prometheus": PrometheusMetricsProvider,
    }


def test_build_metrics_provider_constructs_prometheus_with_configured_base_url(monkeypatch):
    monkeypatch.setattr(
        tools_module, "get_settings", lambda: Settings(metrics_provider="prometheus", prometheus_url="http://custom-host:9999")
    )
    provider = tools_module.build_metrics_provider()
    assert isinstance(provider, PrometheusMetricsProvider)
    assert provider._base_url == "http://custom-host:9999"


def test_build_metrics_provider_reads_registry_dynamically(monkeypatch):
    """A provider added to the registry at test time is picked up without
    any change to build_metrics_provider() itself -- proving selection is
    driven by the registry, not a hidden branch."""

    class FakeMetricsProvider:
        def __init__(self):
            self.marker = "fake"

    monkeypatch.setitem(tools_module.METRICS_PROVIDER_REGISTRY, "fake", FakeMetricsProvider)
    monkeypatch.setattr(tools_module, "get_settings", lambda: Settings(metrics_provider="fake"))

    provider = tools_module.build_metrics_provider()
    assert isinstance(provider, FakeMetricsProvider)
    assert provider.marker == "fake"


# ---------------------------------------------------------------------------
# Default suite never makes an external call
# ---------------------------------------------------------------------------


def test_query_metrics_tool_under_default_settings_makes_no_external_call(monkeypatch):
    def _boom(*args, **kwargs):
        raise AssertionError("no external HTTP call should happen under the default mock provider")

    monkeypatch.setattr(httpx.Client, "get", _boom)

    from app.agent.investigation.tools import query_metrics

    result = query_metrics.invoke({"service": "checkout-service", "metric": "5xx_error_rate", "minutes_back": 15})
    assert result["provider_source"] == "mock"
    assert set(result.keys()) == {
        "service", "metric", "metric_semantic", "window_minutes", "baseline", "current", "unit",
        "provider_source", "query_provenance",
    }
