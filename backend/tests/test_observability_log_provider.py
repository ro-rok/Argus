"""M8.3 offline contract tests for the log-provider boundary
(app/providers/observability/logs/). No live provider or infrastructure is
used anywhere in this file -- `docker compose logs` output is entirely
faked via monkeypatching StructuredLogProvider._fetch_raw_lines (or
subprocess.run directly for the command-failure test), matching M7/M8.1's
"mocked filesystem/subprocess responses for default tests" convention.
"""

import json
import subprocess
from datetime import datetime

import pytest

from app.agent.investigation import tools as tools_module
from app.core.config import Settings
from app.providers.observability.logs.base import LogProviderCommandError, to_tool_result_dict
from app.providers.observability.logs.mock import MockLogProvider
from app.providers.observability.logs.recent import RecentStructuredLogProvider
from app.providers.observability.logs.structured import StructuredLogProvider


def _line(timestamp: str, service: str, request_id: str, message: str = "http_request", **extra) -> str:
    payload = {"timestamp": timestamp, "level": "INFO", "service": service, "request_id": request_id, "message": message}
    payload.update(extra)
    return json.dumps(payload)


SAMPLE_LINES = [
    _line("2026-07-08T07:30:00", "gateway", "req-A", path="/products", status_code=200),
    _line("2026-07-08T07:30:05", "gateway", "req-A", message="dependency_call", dependency="checkout-service", status_code="200"),
    _line("2026-07-08T07:31:00", "gateway", "req-B", path="/checkout", status_code=502),
    'INFO:     172.18.0.4:1234 - "GET /metrics HTTP/1.1" 200 OK',  # uvicorn access-log noise, must be skipped
    "",
]


def _provider_with_lines(monkeypatch, lines=SAMPLE_LINES) -> StructuredLogProvider:
    provider = StructuredLogProvider(log_source="testbed")
    monkeypatch.setattr(provider, "_fetch_raw_lines", lambda service: lines)
    return provider


# ---------------------------------------------------------------------------
# Structured provider: match / empty / filters / ordering / bounding
# ---------------------------------------------------------------------------


def test_structured_log_match(monkeypatch):
    provider = _provider_with_lines(monkeypatch)
    result = provider.search_logs(
        service="gateway",
        query="checkout-service",
        start_time=datetime(2026, 7, 8, 7, 0, 0),
        end_time=datetime(2026, 7, 8, 8, 0, 0),
    )
    assert result.match_count == 1
    assert "checkout-service" in result.entries[0].message
    assert result.provider_source == "structured"


def test_structured_empty_log_result(monkeypatch):
    provider = _provider_with_lines(monkeypatch)
    result = provider.search_logs(
        service="gateway",
        query="nonexistent-keyword-xyz",
        start_time=datetime(2026, 7, 8, 7, 0, 0),
        end_time=datetime(2026, 7, 8, 8, 0, 0),
    )
    assert result.match_count == 0
    assert result.entries == ()


def test_structured_skips_non_json_noise(monkeypatch):
    provider = _provider_with_lines(monkeypatch)
    result = provider.search_logs(
        service="gateway",
        query="",
        start_time=datetime(2026, 7, 8, 7, 0, 0),
        end_time=datetime(2026, 7, 8, 8, 0, 0),
    )
    assert result.match_count == 3  # only the 3 valid JSON lines; uvicorn noise + blank line excluded


def test_structured_service_argument_threaded_to_fetch_call(monkeypatch):
    calls = []

    def fake_fetch(service):
        calls.append(service)
        return SAMPLE_LINES

    provider = StructuredLogProvider(log_source="testbed")
    monkeypatch.setattr(provider, "_fetch_raw_lines", fake_fetch)
    provider.search_logs(
        service="checkout-service",
        query="",
        start_time=datetime(2026, 7, 8, 7, 0, 0),
        end_time=datetime(2026, 7, 8, 8, 0, 0),
    )
    assert calls == ["checkout-service"]


def test_structured_time_filtering(monkeypatch):
    provider = _provider_with_lines(monkeypatch)
    result = provider.search_logs(
        service="gateway",
        query="",
        start_time=datetime(2026, 7, 8, 7, 30, 30),
        end_time=datetime(2026, 7, 8, 8, 0, 0),
    )
    assert result.match_count == 1
    assert result.entries[0].request_id == "req-B"


def test_structured_request_id_filtering(monkeypatch):
    provider = _provider_with_lines(monkeypatch)
    result = provider.search_logs(
        service="gateway",
        query="",
        start_time=datetime(2026, 7, 8, 7, 0, 0),
        end_time=datetime(2026, 7, 8, 8, 0, 0),
        request_id="req-A",
    )
    assert result.match_count == 2
    assert all(entry.request_id == "req-A" for entry in result.entries)


def test_structured_deterministic_ordering_regardless_of_source_order(monkeypatch):
    reversed_lines = list(reversed(SAMPLE_LINES))
    provider = _provider_with_lines(monkeypatch, lines=reversed_lines)
    result = provider.search_logs(
        service="gateway",
        query="",
        start_time=datetime(2026, 7, 8, 7, 0, 0),
        end_time=datetime(2026, 7, 8, 8, 0, 0),
    )
    timestamps = [entry.timestamp for entry in result.entries]
    assert timestamps == sorted(timestamps)


def test_structured_bounded_result_count(monkeypatch):
    many_lines = [_line(f"2026-07-08T07:{i:02d}:00", "gateway", f"req-{i}") for i in range(10)]
    provider = _provider_with_lines(monkeypatch, lines=many_lines)
    result = provider.search_logs(
        service="gateway",
        query="",
        start_time=datetime(2026, 7, 8, 7, 0, 0),
        end_time=datetime(2026, 7, 8, 8, 0, 0),
        limit=3,
    )
    assert result.match_count == 3


def test_structured_log_provider_command_failure_does_not_leak_stderr_content(monkeypatch):
    class FakeCompletedProcess:
        returncode = 1
        stdout = ""
        stderr = "some docker daemon detail with token=abc123"

    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: FakeCompletedProcess())
    provider = StructuredLogProvider(log_source="testbed")

    with pytest.raises(LogProviderCommandError) as exc_info:
        provider._fetch_raw_lines("gateway")
    assert "abc123" not in str(exc_info.value)


# ---------------------------------------------------------------------------
# Mock preservation + mock/real typed-shape parity
# ---------------------------------------------------------------------------


def test_mock_log_provider_preserves_keyword_matching_behavior():
    provider = MockLogProvider()
    result = provider.search_logs(
        service="checkout-service",
        query="promo_code null cache",
        start_time=datetime(2026, 1, 1),
        end_time=datetime(2026, 1, 1, 0, 30),
    )
    assert result.match_count == 2
    assert any("PromoCodeResolver" in entry.message for entry in result.entries)


def test_mock_log_provider_empty_for_unmatched_query():
    provider = MockLogProvider()
    result = provider.search_logs(
        service="checkout-service",
        query="totally unrelated text",
        start_time=datetime(2026, 1, 1),
        end_time=datetime(2026, 1, 1, 0, 30),
    )
    assert result.match_count == 0


def test_mock_and_structured_log_result_dict_shape_parity(monkeypatch):
    mock_result = MockLogProvider().search_logs(
        service="checkout-service",
        query="promo_code null cache",
        start_time=datetime(2026, 1, 1),
        end_time=datetime(2026, 1, 1, 0, 30),
    )
    structured_result = _provider_with_lines(monkeypatch).search_logs(
        service="gateway",
        query="",
        start_time=datetime(2026, 7, 8, 7, 0, 0),
        end_time=datetime(2026, 7, 8, 8, 0, 0),
    )

    mock_dict = to_tool_result_dict(mock_result)
    structured_dict = to_tool_result_dict(structured_result)
    assert set(mock_dict.keys()) == set(structured_dict.keys())
    assert mock_dict["provider_source"] == "mock"
    assert structured_dict["provider_source"] == "structured"


# ---------------------------------------------------------------------------
# Provider selection
# ---------------------------------------------------------------------------


def test_build_log_provider_selects_mock_by_default(monkeypatch):
    monkeypatch.setattr(tools_module, "get_settings", lambda: Settings(log_provider="mock"))
    assert isinstance(tools_module.build_log_provider(), MockLogProvider)


def test_build_log_provider_selects_structured(monkeypatch):
    monkeypatch.setattr(
        tools_module, "get_settings", lambda: Settings(log_provider="structured", testbed_log_source="testbed")
    )
    assert isinstance(tools_module.build_log_provider(), StructuredLogProvider)


def test_build_log_provider_rejects_unknown_value(monkeypatch):
    monkeypatch.setattr(tools_module, "get_settings", lambda: Settings(log_provider="loki"))
    with pytest.raises(ValueError, match="Unsupported LOG_PROVIDER"):
        tools_module.build_log_provider()


# ---------------------------------------------------------------------------
# M8.3.1: explicit registry (not an if/elif chain)
# ---------------------------------------------------------------------------


def test_log_provider_registry_contains_expected_providers():
    assert tools_module.LOG_PROVIDER_REGISTRY == {
        "mock": MockLogProvider,
        "structured": RecentStructuredLogProvider,
    }


def test_build_log_provider_constructs_structured_with_configured_log_source(monkeypatch):
    monkeypatch.setattr(
        tools_module, "get_settings", lambda: Settings(log_provider="structured", testbed_log_source="/custom/testbed")
    )
    provider = tools_module.build_log_provider()
    assert isinstance(provider, StructuredLogProvider)
    assert provider._log_source == "/custom/testbed"


def test_build_log_provider_reads_registry_dynamically(monkeypatch):
    """A provider added to the registry at test time is picked up without
    any change to build_log_provider() itself -- proving selection is
    driven by the registry, not a hidden branch."""

    class FakeLogProvider:
        def __init__(self):
            self.marker = "fake"

    monkeypatch.setitem(tools_module.LOG_PROVIDER_REGISTRY, "fake", FakeLogProvider)
    monkeypatch.setattr(tools_module, "get_settings", lambda: Settings(log_provider="fake"))

    provider = tools_module.build_log_provider()
    assert isinstance(provider, FakeLogProvider)
    assert provider.marker == "fake"


# ---------------------------------------------------------------------------
# Default suite never makes an external call
# ---------------------------------------------------------------------------


def test_search_logs_tool_under_default_settings_makes_no_external_call(monkeypatch):
    def _boom(*args, **kwargs):
        raise AssertionError("no subprocess call should happen under the default mock provider")

    monkeypatch.setattr(subprocess, "run", _boom)

    from app.agent.investigation.tools import search_logs

    result = search_logs.invoke({"service": "checkout-service", "query": "promo_code null cache", "minutes_back": 30})
    assert result["provider_source"] == "mock"
    assert set(result.keys()) == {
        "service", "query", "window_minutes", "match_count", "returned_count", "truncated", "log_lines", "hints",
            "provider_source", "query_provenance",
    }
