"""M8.5 Phase 4: proves a completed incident's tool evidence actually came
from the real M8.3 observability providers (`provider_source="prometheus"`/
`"structured"`), not the deterministic mock (`provider_source="mock"`).

Pure-Python, no imports from `app.*` -- every field this module reads
(`evidence[i]["tool"]`, `evidence[i]["result"]["provider_source"]`,
`evidence[i]["result"]["query_provenance"]`) is already part of the
long-stable LLM-visible tool-result dict shape (see
`app/providers/observability/{metrics,logs}/base.py`'s
`to_tool_result_dict()`), so this module only reads plain dicts.
"""

from __future__ import annotations

from dataclasses import dataclass, field

REAL_METRICS_PROVIDER_SOURCE = "prometheus"
REAL_LOG_PROVIDER_SOURCE = "structured"
MOCK_PROVIDER_SOURCE = "mock"


@dataclass(frozen=True)
class ProviderSourceSummary:
    query_metrics_provider_sources: tuple[str | None, ...] = field(default_factory=tuple)
    search_logs_provider_sources: tuple[str | None, ...] = field(default_factory=tuple)
    contains_mock_evidence: bool = False
    query_provenance_present_for_real_evidence: bool = True

    @property
    def has_prometheus_metric_evidence(self) -> bool:
        return REAL_METRICS_PROVIDER_SOURCE in self.query_metrics_provider_sources

    @property
    def has_structured_log_evidence(self) -> bool:
        return REAL_LOG_PROVIDER_SOURCE in self.search_logs_provider_sources

    @property
    def all_real_no_mock(self) -> bool:
        return (
            self.has_prometheus_metric_evidence
            and self.has_structured_log_evidence
            and not self.contains_mock_evidence
            and self.query_provenance_present_for_real_evidence
        )

    def to_dict(self) -> dict:
        return {
            "query_metrics_provider_sources": list(self.query_metrics_provider_sources),
            "search_logs_provider_sources": list(self.search_logs_provider_sources),
            "contains_mock_evidence": self.contains_mock_evidence,
            "has_prometheus_metric_evidence": self.has_prometheus_metric_evidence,
            "has_structured_log_evidence": self.has_structured_log_evidence,
            "query_provenance_present_for_real_evidence": self.query_provenance_present_for_real_evidence,
            "all_real_no_mock": self.all_real_no_mock,
        }


def summarize_provider_sources(evidence: list[dict]) -> ProviderSourceSummary:
    metrics_sources: list[str | None] = []
    log_sources: list[str | None] = []
    mock_found = False
    provenance_present = True

    for entry in evidence or []:
        if entry.get("status") == "failed":
            continue
        tool = entry.get("tool")
        result = entry.get("result") or {}
        if not isinstance(result, dict):
            continue
        source = result.get("provider_source")

        if tool == "query_metrics":
            metrics_sources.append(source)
        elif tool == "search_logs":
            log_sources.append(source)
        else:
            continue

        if source == MOCK_PROVIDER_SOURCE:
            mock_found = True
        if source in (REAL_METRICS_PROVIDER_SOURCE, REAL_LOG_PROVIDER_SOURCE) and not result.get("query_provenance"):
            provenance_present = False

    return ProviderSourceSummary(
        query_metrics_provider_sources=tuple(metrics_sources),
        search_logs_provider_sources=tuple(log_sources),
        contains_mock_evidence=mock_found,
        query_provenance_present_for_real_evidence=provenance_present,
    )
