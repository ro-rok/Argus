"""Shared structured-logging + Prometheus instrumentation for the ARGUS M8.2
chaos testbed (gateway, product-catalog-service, checkout-service,
payment-service).

Standalone leaf module: zero import edges to backend/app, backend/evaluations,
or backend/chaos. This is a throwaway observability testbed, not part of the
ARGUS production agent or its evaluation contracts.

Every service imports this module for:
  - request_id extraction/generation + propagation to downstream calls
  - structured JSON logging with request_id automatically attached
  - the six required Prometheus metrics with service/endpoint/status_code/
    dependency labels
  - a /healthz and /metrics endpoint via install_observability()
"""

from __future__ import annotations

import contextvars
import json
import logging
import os
import sys
import time
import uuid
from typing import Any, Awaitable, Callable

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware

REQUEST_ID_HEADER = "X-Request-Id"

_request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")


def get_current_request_id() -> str:
    return _request_id_ctx.get()


# ---------------------------------------------------------------------------
# Structured JSON logging
# ---------------------------------------------------------------------------

_EXTRA_LOG_FIELDS = ("event", "method", "path", "status_code", "duration_ms", "dependency", "url", "error")


class _RequestIdLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _request_id_ctx.get()
        return True


class _JsonFormatter(logging.Formatter):
    def __init__(self, service_name: str):
        super().__init__()
        self._service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "service": self._service_name,
            "request_id": getattr(record, "request_id", "-"),
            "message": record.getMessage(),
        }
        for key in _EXTRA_LOG_FIELDS:
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        return json.dumps(payload)


def setup_json_logging(service_name: str) -> logging.Logger:
    logger = logging.getLogger(service_name)
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_JsonFormatter(service_name))
    handler.addFilter(_RequestIdLogFilter())
    logger.addHandler(handler)
    logger.propagate = False
    return logger


# ---------------------------------------------------------------------------
# Prometheus metrics (required set, per M8.2 spec)
# ---------------------------------------------------------------------------

HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total", "Total HTTP requests received", ["service", "endpoint", "status_code"]
)
HTTP_REQUEST_ERRORS_TOTAL = Counter(
    "http_request_errors_total",
    "Total HTTP requests that resulted in a 4xx/5xx status",
    ["service", "endpoint", "status_code"],
)
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds", "HTTP request duration in seconds", ["service", "endpoint"]
)
DEPENDENCY_REQUESTS_TOTAL = Counter(
    "dependency_requests_total", "Total outbound dependency calls", ["service", "dependency", "status_code"]
)
DEPENDENCY_ERRORS_TOTAL = Counter(
    "dependency_errors_total",
    "Total outbound dependency calls that errored (4xx/5xx/timeout/connection_error)",
    ["service", "dependency", "status_code"],
)
DEPENDENCY_DURATION_SECONDS = Histogram(
    "dependency_duration_seconds", "Outbound dependency call duration in seconds", ["service", "dependency"]
)


CPU_UTILIZATION_PERCENT = Gauge(
    "utilization_percent", "CPU used since the previous scrape, as a percent of the container's CPU limit", ["service"]
)


class CgroupCpuSampler:
    """Reads the container's own cgroup v2 CPU accounting, so it includes every
    process in the container. Returns `None` when there is nothing to compare
    with, or no cgroup v2 (no value is better than an invented one)."""

    def __init__(self, root: str = "/sys/fs/cgroup", clock: Callable[[], float] = time.monotonic):
        self._root = root
        self._clock = clock
        self._previous: tuple[float, int] | None = None

    def sample(self) -> float | None:
        try:
            with open(f"{self._root}/cpu.stat", encoding="ascii") as handle:
                usage = int(dict(line.split() for line in handle)["usage_usec"])
            with open(f"{self._root}/cpu.max", encoding="ascii") as handle:
                quota, period = handle.read().split()
        except (OSError, KeyError, ValueError):
            return None
        cpus = (os.cpu_count() or 1) if quota == "max" else int(quota) / int(period)
        now = self._clock()
        previous, self._previous = self._previous, (now, usage)
        if previous is None or now <= previous[0]:
            return None
        return 100.0 * (usage - previous[1]) / ((now - previous[0]) * 1_000_000 * cpus)


def _endpoint_label(request: Request) -> str:
    """Prefer the matched route template (e.g. /products/{product_id}) over
    the raw path, so per-request-id paths don't explode the label
    cardinality. Falls back to the raw path for unmatched routes (404s)."""
    route = request.scope.get("route")
    path_template = getattr(route, "path", None)
    return path_template or request.url.path


class RequestIdAndMetricsMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, service_name: str, logger: logging.Logger):
        super().__init__(app)
        self._service_name = service_name
        self._logger = logger

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        incoming_request_id = request.headers.get(REQUEST_ID_HEADER)
        request_id = incoming_request_id or str(uuid.uuid4())
        token = _request_id_ctx.set(request_id)
        start = time.perf_counter()
        response: Response | None = None
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            duration = time.perf_counter() - start
            endpoint = _endpoint_label(request)
            if response is not None:
                response.headers[REQUEST_ID_HEADER] = request_id
            HTTP_REQUESTS_TOTAL.labels(self._service_name, endpoint, str(status_code)).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(self._service_name, endpoint).observe(duration)
            if status_code >= 400:
                HTTP_REQUEST_ERRORS_TOTAL.labels(self._service_name, endpoint, str(status_code)).inc()
            self._logger.info(
                "http_request",
                extra={
                    "event": "http_request",
                    "method": request.method,
                    "path": endpoint,
                    "status_code": status_code,
                    "duration_ms": round(duration * 1000, 2),
                },
            )
            _request_id_ctx.reset(token)


def install_observability(app: FastAPI, service_name: str, logger: logging.Logger) -> None:
    app.add_middleware(RequestIdAndMetricsMiddleware, service_name=service_name, logger=logger)

    cpu_sampler = CgroupCpuSampler()

    @app.get("/metrics")
    async def metrics() -> Response:
        utilization = cpu_sampler.sample()
        if utilization is not None:
            CPU_UTILIZATION_PERCENT.labels(service_name).set(utilization)
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/healthz")
    async def healthz() -> dict:
        return {"status": "ok", "service": service_name}


# ---------------------------------------------------------------------------
# Outbound dependency calls: metrics + logging + request_id propagation
# ---------------------------------------------------------------------------


async def call_dependency(
    *,
    service_name: str,
    dependency: str,
    method: str,
    url: str,
    logger: logging.Logger,
    timeout_seconds: float,
    json_body: dict | None = None,
) -> httpx.Response:
    """Makes an outbound HTTP call, propagating the current request_id and
    recording dependency_requests_total/dependency_errors_total/
    dependency_duration_seconds. Raises the underlying httpx exception on
    timeout/connection failure -- callers that want an HTTP error response
    instead should use call_dependency_or_raise."""
    request_id = get_current_request_id()
    headers = {REQUEST_ID_HEADER: request_id}
    start = time.perf_counter()
    status_code_label = "error"
    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            response = await client.request(method, url, headers=headers, json=json_body)
        status_code_label = str(response.status_code)
        return response
    except httpx.TimeoutException:
        status_code_label = "timeout"
        raise
    except httpx.HTTPError:
        status_code_label = "connection_error"
        raise
    finally:
        duration = time.perf_counter() - start
        DEPENDENCY_REQUESTS_TOTAL.labels(service_name, dependency, status_code_label).inc()
        DEPENDENCY_DURATION_SECONDS.labels(service_name, dependency).observe(duration)
        if status_code_label in ("timeout", "connection_error") or status_code_label[:1] in ("4", "5"):
            DEPENDENCY_ERRORS_TOTAL.labels(service_name, dependency, status_code_label).inc()
        logger.info(
            "dependency_call",
            extra={
                "event": "dependency_call",
                "dependency": dependency,
                "method": method,
                "url": url,
                "status_code": status_code_label,
                "duration_ms": round(duration * 1000, 2),
            },
        )


async def call_dependency_or_raise(
    *,
    service_name: str,
    dependency: str,
    method: str,
    url: str,
    logger: logging.Logger,
    timeout_seconds: float,
    json_body: dict | None = None,
) -> httpx.Response:
    """Same as call_dependency, but converts a timeout/connection failure
    into a FastAPI HTTPException (504/502) instead of propagating the raw
    httpx exception."""
    try:
        return await call_dependency(
            service_name=service_name,
            dependency=dependency,
            method=method,
            url=url,
            logger=logger,
            timeout_seconds=timeout_seconds,
            json_body=json_body,
        )
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail=f"{dependency} timed out") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"{dependency} unreachable") from exc
