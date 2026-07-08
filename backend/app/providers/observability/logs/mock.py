"""M8.3: MockLogProvider -- the pre-M8.3 `search_logs` tool's static
keyword-matched log-line templates, relocated behind the LogProvider
protocol with zero change to its behavior or output values. This stays the
DEFAULT provider (LOG_PROVIDER=mock) so the offline test suite makes zero
external calls.

start_time/end_time/request_id/limit are accepted (the LogProvider protocol
requires them) but intentionally ignored -- the original function never had
a time-window or request_id concept, only a fixed set of keyword-matched
templates.
"""

from app.providers.observability.logs.base import (
    DEFAULT_LOG_RESULT_LIMIT,
    LogEntry,
    LogQueryResult,
)

_LOG_TEMPLATES = [
    (("promo", "discount", "null", "cache"), [
        "ERROR checkout-service: NullPointerException in PromoCodeResolver.lookup() - promo_code not found in refactored cache, no fallback path",
        "ERROR checkout-service: unhandled exception processing POST /checkout, promo_code=SUMMER25",
    ]),
    (("timeout", "latency", "slow"), [
        "WARN shipping-service: client timeout after 500ms waiting for ShipRight rate API",
        "ERROR shipping-service: request to carrier-rate-api timed out (attempt 1/1, no retry configured)",
    ]),
    (("pool", "redis", "connection"), [
        "ERROR cart-service: RedisConnectionError: connection pool exhausted (max_connections=20, in_use=20)",
        "WARN cart-service: request queued waiting for available Redis connection >500ms",
    ]),
    (("5xx", "error", "exception", "500"), [
        "ERROR: 500 Internal Server Error - unhandled exception in request handler",
        "ERROR: request failed with status 500 after 1 retry",
    ]),
]


class MockLogProvider:
    def search_logs(
        self,
        *,
        service: str,
        query: str,
        start_time,
        end_time,
        request_id: str | None = None,
        limit: int = DEFAULT_LOG_RESULT_LIMIT,
    ) -> LogQueryResult:
        query_l = query.lower()
        matches = []
        for keywords, lines in _LOG_TEMPLATES:
            if any(k in query_l for k in keywords):
                matches.extend(lines)
        matches = matches[:limit]

        window_minutes = max(1, round((end_time - start_time).total_seconds() / 60))
        entries = tuple(
            LogEntry(timestamp=end_time.isoformat(), service=service, message=line, request_id=None, level=None)
            for line in matches
        )
        return LogQueryResult(
            service=service,
            query=query,
            window_minutes=window_minutes,
            entries=entries,
            provider_source="mock",
            query_provenance={},
        )
