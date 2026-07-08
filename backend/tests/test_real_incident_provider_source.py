"""M8.5 offline tests: provider_source summarization must catch any mock
evidence slipping into what is meant to be a real-provider run record."""

from chaos.real_incident.provider_source import summarize_provider_sources


def _evidence(tool: str, provider_source: str | None, *, provenance: dict | None = None, status: str = "ok") -> dict:
    return {
        "tool": tool,
        "status": status,
        "result": {"provider_source": provider_source, "query_provenance": provenance if provenance is not None else {"x": 1}},
    }


def test_real_prometheus_and_structured_evidence_passes():
    evidence = [_evidence("query_metrics", "prometheus"), _evidence("search_logs", "structured")]
    summary = summarize_provider_sources(evidence)
    assert summary.has_prometheus_metric_evidence is True
    assert summary.has_structured_log_evidence is True
    assert summary.contains_mock_evidence is False
    assert summary.all_real_no_mock is True


def test_mock_evidence_is_caught():
    evidence = [_evidence("query_metrics", "prometheus"), _evidence("search_logs", "mock")]
    summary = summarize_provider_sources(evidence)
    assert summary.contains_mock_evidence is True
    assert summary.all_real_no_mock is False


def test_all_mock_evidence_fails_the_real_run_check():
    evidence = [_evidence("query_metrics", "mock"), _evidence("search_logs", "mock")]
    summary = summarize_provider_sources(evidence)
    assert summary.has_prometheus_metric_evidence is False
    assert summary.has_structured_log_evidence is False
    assert summary.contains_mock_evidence is True
    assert summary.all_real_no_mock is False


def test_no_metric_evidence_at_all_fails_the_real_run_check():
    evidence = [_evidence("search_logs", "structured")]
    summary = summarize_provider_sources(evidence)
    assert summary.has_prometheus_metric_evidence is False
    assert summary.all_real_no_mock is False


def test_missing_query_provenance_for_real_evidence_is_flagged():
    evidence = [_evidence("query_metrics", "prometheus", provenance={}), _evidence("search_logs", "structured")]
    summary = summarize_provider_sources(evidence)
    assert summary.query_provenance_present_for_real_evidence is False
    assert summary.all_real_no_mock is False


def test_failed_tool_calls_are_excluded_from_the_summary():
    evidence = [_evidence("query_metrics", "mock", status="failed"), _evidence("query_metrics", "prometheus"), _evidence("search_logs", "structured")]
    summary = summarize_provider_sources(evidence)
    assert summary.contains_mock_evidence is False
    assert summary.all_real_no_mock is True


def test_non_metrics_or_logs_tool_calls_are_ignored():
    evidence = [
        {"tool": "list_recent_deploys", "status": "ok", "result": {"deploys": []}},
        _evidence("query_metrics", "prometheus"),
        _evidence("search_logs", "structured"),
    ]
    summary = summarize_provider_sources(evidence)
    assert summary.all_real_no_mock is True
