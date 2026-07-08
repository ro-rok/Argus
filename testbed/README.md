# ARGUS M8.2 — Real Microservice Testbed

## Status

**Built now (M8.2):** a small, purpose-built four-service system (not the
full Google "Online Boutique" — see "Why a custom testbed" below), Docker
Compose deployment, Prometheus instrumentation, and a lightweight load
generator. This is a real, running, independently observable system —
nothing here talks to ARGUS yet.

**Explicitly out of scope for this milestone** (deferred to M8.3+):
- Real fault injection (SIGKILL, latency injection, resource pressure) — the
  frozen `ARGUS_CHAOS_SCENARIO_V1` contract (`backend/chaos/`, M8.1) already
  describes what these experiments *are*; M8.3 is the controller that
  actually drives them against this testbed.
- Wiring ARGUS's `metrics query`/`log search` tools to hit this stack
  instead of returning mocked data.
- A chaos evaluator scoring the agent's hypothesis against
  `ground_truth_causal_dimensions`.

**M8.4 addendum:** real fault injection now exists (`backend/chaos/controller/`,
`backend/chaos/cli.py`) and is driven entirely externally against these
containers -- no service's own application code changed. Two small
M8.2-testbed additions were required to make that possible: `payment-service`
gained the `NET_ADMIN` capability and the `iproute2` package (`tc`, for
chaos-002's netem latency injection) and `product-catalog-service` gained
`stress-ng`/`procps` (for chaos-003's bounded CPU pressure). See
`backend/chaos/README.md` for the controller's own scope and safety model.

## Why a custom testbed instead of Online Boutique

The original ROADMAP.md M8 prompt named Google's "Online Boutique" (~10
services, polyglot: Go/Java/C#/Node/Python). For what M8.2 actually needs —
a real dependency chain producing real Prometheus metrics and structured
logs with a propagated `request_id`, small enough to run comfortably in a
Codespace — a purpose-built 4-service Python/FastAPI chain gives the same
causal-investigation shape (a downstream dependency's fault surfacing as an
upstream symptom) at a fraction of the resource footprint and with zero
polyglot build complexity. Service names (`payment-service`,
`checkout-service`, `product-catalog-service`) are deliberately taken
verbatim from the closed `ServiceSlug` vocabulary already frozen in
`backend/chaos/schemas.py` (`ARGUS_CHAOS_SCENARIO_V1`), so the three
committed chaos scenarios (chaos-001/002/003) can target this testbed
directly in M8.3 with no name-translation layer.

## Architecture

```
load-generator ──▶ gateway ──▶ product-catalog-service
                       │
                       └──────▶ checkout-service ──▶ payment-service

Prometheus ── scrapes /metrics on gateway, product-catalog-service,
              checkout-service, payment-service (5s interval)
```

- **gateway** — user-facing entrypoint. `GET /products`, `GET
  /products/{id}` proxy to product-catalog-service; `POST /checkout` proxies
  to checkout-service.
- **product-catalog-service** — static in-memory product list, no outbound
  dependencies.
- **checkout-service** — `POST /checkout` calls payment-service's `POST
  /charge`. Its dependency timeout (`PAYMENT_DEPENDENCY_TIMEOUT_SECONDS`,
  default `3.0`s) is deliberately lower than the `9000`ms latency
  chaos-002 (`backend/chaos/scenarios/chaos-002.yaml`) will later inject
  into payment-service, so that future fault produces a real client-side
  timeout (504) rather than a long hang.
- **payment-service** — terminal node. Pure and deterministic; no injected
  delay, no fault-injection hook of any kind (that's M8.3's job, driven
  externally against the container, never baked into this code).
- **load-generator** — a simple Python loop (~1 request group/second)
  driving `GET /products` → `GET /products/{id}` → `POST /checkout` through
  the gateway, so Prometheus and the logs always have live traffic.

Every service:
- generates or propagates an `X-Request-Id` header (see
  `common/observability.py`) — the same id flows gateway → checkout-service
  → payment-service unchanged.
- logs structured JSON (`timestamp`, `level`, `service`, `request_id`,
  `message`, plus event-specific fields) to stdout.
- exposes `GET /metrics` (Prometheus text format) and `GET /healthz`.

Required metrics (all six, labeled by `service`/`endpoint`/`status_code`/
`dependency`): `http_requests_total`, `http_request_errors_total`,
`http_request_duration_seconds`, `dependency_requests_total`,
`dependency_errors_total`, `dependency_duration_seconds`.

## Package layout

| Path | Purpose |
|---|---|
| `common/observability.py` | Shared structured logging, request_id propagation, and Prometheus instrumentation. Zero import edges to `backend/app`, `backend/evaluations`, or `backend/chaos`. |
| `gateway/`, `catalog_service/`, `checkout_service/`, `payment_service/` | One FastAPI app each. All four Dockerfiles use `testbed/` (this directory) as their build context so they can `COPY common/` alongside their own service directory. |
| `load_generator/` | Standalone traffic generator (plain `requests` loop, no FastAPI). |
| `prometheus/prometheus.yml` | Scrape config — one job per service, 5s interval. |
| `docker-compose.yml` | The whole stack: isolated bridge network (`argus-testbed-net`), one named volume (Prometheus data), per-service health checks, CPU/memory limits, `argus.testbed`/`argus.chaos-eligible` labels. |
| `scripts/start.sh` / `scripts/stop.sh` | Single startup/shutdown commands. |
| `scripts/preflight.py` | Stdlib-only (no dependency on any venv) end-to-end health/observability check — see below. |
| `tests/` | Service unit tests (FastAPI `TestClient` + real in-thread uvicorn servers for cross-service calls) that run **without Docker**, using the isolated `testbed/.venv` (see below). |

## Running it

```bash
cd testbed
./scripts/start.sh          # single startup command: docker compose up -d --build
python3 scripts/preflight.py  # end-to-end health/observability check (stdlib only)
./scripts/stop.sh            # single shutdown command: docker compose down
```

Ports published to the host: `8080` (gateway), `9090` (Prometheus).
`product-catalog-service`, `checkout-service`, and `payment-service` are
reachable only from inside `argus-testbed-net` — the preflight script talks
to them exclusively through the gateway and through Prometheus's own API,
never by publishing their ports to the host.

## Preflight checks (`scripts/preflight.py`)

1. Docker and Compose are installed and runnable.
2. Every service (`gateway`, `product-catalog-service`, `checkout-service`,
   `payment-service`, `prometheus`) reports Docker health status `healthy`;
   `load-generator` (no healthcheck — it's a client, not a served endpoint)
   is running.
3. Gateway serves real traffic (`GET /healthz`, `GET /products`).
4. A `POST /checkout` (sent with a known `X-Request-Id`) succeeds end to end
   through checkout-service → payment-service and returns a
   `transaction_id`.
5. Prometheus itself is reachable (`/-/healthy`).
6. Prometheus has actively scraped all four instrumented services
   (`/api/v1/targets`, `health: "up"` for every job).
7. `http_requests_total` has at least one sample labeled with every
   service's name (`/api/v1/query`).
8. The exact `X-Request-Id` from check 4 appears in `docker compose logs`
   for at least two different services (proves real request_id propagation,
   not just that the header exists in code).

## Service unit tests (no Docker)

`testbed/tests` is deliberately independent of `backend/tests` and has its
own isolated venv (`testbed/.venv`, gitignored exactly like the root
`.venv`) so it never touches `backend/requirements.txt` or the root
`pyproject.toml`:

```bash
cd testbed
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests -q
```

checkout-service's and gateway's dependency calls are exercised against
*real* in-thread uvicorn servers (see `tests/conftest.py`'s
`run_app_in_thread_factory`), not mocks — including a real 504 test that
drives a deliberately slow payment endpoint past checkout's configured
timeout, and a real 502 test against an unreachable port.

## Non-goals for this milestone

No Kubernetes, no OpenTelemetry, no Loki/Elasticsearch, no Chaos Mesh, no
frontend code, no ARGUS provider integration, no fault injection. No file
under `backend/app/`, `backend/evaluations/`, or `backend/chaos/` changed;
`ARGUS_E2E_BASELINE_V1` and every frozen M7/M8.1 artifact remain untouched.
