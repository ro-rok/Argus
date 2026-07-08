"""M8.3: MockMetricsProvider -- the pre-M8.3 `query_metrics` tool's random-
generation logic, relocated behind the MetricsProvider protocol with zero
change to its behavior or output values. This stays the DEFAULT provider
(METRICS_PROVIDER=mock) so the offline test suite and the frozen
ARGUS_E2E_BASELINE_V1 / structured-causal-comparison benchmarks keep making
zero external calls and keep seeing exactly the same per-process,
(service, metric)-seeded values they always have.

Deliberately permissive, unlike PrometheusMetricsProvider: an unrecognized
metric name still falls through to a generic baseline/current pair with
metric_semantic=None instead of raising UnsupportedMetricSemanticError --
that has always been this mock's behavior and changing it would be a
behavior change, not a relocation.
"""

import random

from app.providers.observability.metrics.base import MetricQueryResult

SIMULATED_INFRA_STATE = {
    "checkout-service": {"active_version": "v2.14.0", "rolled_back": False},
    "payment-service": {"active_version": "v5.2.1", "rolled_back": False},
    "cart-service": {"active_version": "v3.9.0", "rolled_back": False},
    "shipping-service": {"active_version": "v1.7.2", "rolled_back": False},
    "product-catalog-service": {"active_version": "v4.1.0", "rolled_back": False},
}


def reset_simulated_infra_state() -> None:
    for service in SIMULATED_INFRA_STATE.values():
        service["rolled_back"] = False


class MockMetricsProvider:
    def query_metric(
        self,
        *,
        service: str,
        metric_name: str,
        metric_semantic: str | None,
        window_minutes: int,
    ) -> MetricQueryResult:
        seed = abs(hash((service, metric_name.lower()))) % (2**32)
        rng = random.Random(seed)
        metric_l = metric_name.lower()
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

        return MetricQueryResult(
            service=service,
            metric_name=metric_name,
            metric_semantic=metric_semantic,
            unit=unit,
            value=current,
            window_minutes=window_minutes,
            baseline=baseline,
            provider_source="mock",
            query_provenance={},
        )
