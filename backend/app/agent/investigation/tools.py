import random

from langchain_core.tools import tool

from app.domain.metrics import infer_metric_semantic

SIMULATED_INFRA_STATE = {
    "checkout-service": {"active_version": "v2.14.0", "rolled_back": False},
    "payment-service": {"active_version": "v5.2.1", "rolled_back": False},
    "cart-service": {"active_version": "v3.9.0", "rolled_back": False},
    "shipping-service": {"active_version": "v1.7.2", "rolled_back": False},
    "product-catalog-service": {"active_version": "v4.1.0", "rolled_back": False},
}


def reset_simulated_infra_state():
    for service in SIMULATED_INFRA_STATE.values():
        service["rolled_back"] = False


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
    seed = abs(hash((service, metric.lower()))) % (2**32)
    rng = random.Random(seed)
    metric_l = metric.lower()
    rolled_back = SIMULATED_INFRA_STATE.get(service, {}).get("rolled_back", False)
    if any(k in metric_l for k in ("error", "5xx", "failure")):
        baseline, unit = round(rng.uniform(0.1, 0.5), 2), "%"
        incident_current = round(baseline * rng.uniform(15, 30), 2)
        current = baseline if rolled_back else incident_current
    elif any(k in metric_l for k in ("latency", "p95", "p99", "response_time")):
        baseline, unit = round(rng.uniform(150, 450)), "ms"
        incident_current = round(baseline * rng.uniform(1.0, 1.3))
        current = baseline if rolled_back else incident_current
    elif any(k in metric_l for k in ("pool", "connection", "saturation")):
        baseline, unit = round(rng.uniform(20, 40)), "% utilized"
        incident_current = round(rng.uniform(85, 100))
        current = baseline if rolled_back else incident_current
    else:
        baseline, unit = round(rng.uniform(20, 60)), "%"
        current = round(baseline * rng.uniform(0.9, 1.1))
    return {
        "service": service,
        "metric": metric,
        "metric_semantic": infer_metric_semantic(metric),
        "window_minutes": minutes_back,
        "baseline": baseline,
        "current": current,
        "unit": unit,
    }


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


@tool
def search_logs(service: str, query: str, minutes_back: int = 30) -> dict:
    """Search recent service logs."""
    query_l = query.lower()
    matches = []
    for keywords, lines in _LOG_TEMPLATES:
        if any(k in query_l for k in keywords):
            matches.extend(lines)
    return {"service": service, "query": query, "window_minutes": minutes_back, "match_count": len(matches), "log_lines": matches}


@tool
def list_recent_deploys(service: str, hours_back: int = 6) -> dict:
    """List recent deploys for a service."""
    return {"service": service, "window_hours": hours_back, "deploys": _DEPLOY_HISTORY.get(service, [])}


TOOLS = [query_metrics, search_logs, list_recent_deploys]
TOOLS_BY_NAME = {tool_.name: tool_ for tool_ in TOOLS}
