"""M9.6: a bounded, concurrent, EXTRA HTTP load generator the chaos
controller may run for the duration of a scenario's fault window, on top of
the M8.2 compose stack's own continuous ~1req/s load-generator container
(which `chaos.controller.runner` has never managed -- see runner.py's
START_LOAD phase docstring).

Why this exists: M8.4's real live run found chaos-003's bounded CPU-pressure
fault genuinely injects (stress-ng really runs, self-restores correctly) but
the ~1req/s baseline load rate is too light to create an observable queueing
backlog against a sub-millisecond in-memory dict lookup -- requests arrive
far enough apart in time that the OS scheduler services each one promptly
even while the container's CPU is under bounded pressure (see ROADMAP.md's
M8.4 entry, docs/progress-notes.md). Concurrent, densely-arriving requests
against a CPU-starved container are what actually produce a queueing-delay
effect large enough to observe -- the "heavier bounded concurrent load
profile" option the M9.6 spec's Phase D names as the preferred fix, chosen
over adding a CPU-utilization metric (this testbed has no cAdvisor/container-
CPU exporter wired to Prometheus at all -- see app/providers/observability/
metrics/prometheus.py's own docstring) and over changing the fault mechanism
itself (stress-ng is untouched, exactly as M8.4 validated it).

Every safety property mirrors `chaos.controller.faults`'s existing pattern
(ABSOLUTE_MAX_CPU_PRESSURE_PERCENT, STRESS_SELF_TIMEOUT_MARGIN_SECONDS):
hardcoded ceilings independent of whatever a scenario file declares, and
deterministic cleanup that does not rely on the amplifier's own internal
deadline. Threads are daemon threads and `stop()` is always called from
`chaos.controller.runner`'s own `finally` block before RESTORE runs, exactly
like every other cleanup step in that method.
"""

from __future__ import annotations

import ssl
import threading
import time

import httpx

_verify_ssl_context_lock = threading.Lock()
_verify_ssl_context: ssl.SSLContext | None = None


def _shared_verify_ssl_context() -> ssl.SSLContext:
    """Lazily builds and caches one process-wide default (certifi-backed)
    SSL context, so every worker thread's `httpx.Client()` reuses the same
    already-loaded trust store instead of each rebuilding its own; full
    certificate verification is preserved, only the redundant repeated
    construction cost is removed."""
    global _verify_ssl_context
    if _verify_ssl_context is None:
        with _verify_ssl_context_lock:
            if _verify_ssl_context is None:
                _verify_ssl_context = httpx.create_ssl_context()
    return _verify_ssl_context


# Kick off the one-time build as soon as this module is imported, in a
# background daemon thread, well before any scenario actually calls
# start(). On this environment the first build was observed to usually take
# 1-2s but occasionally spike much higher (certificate-store/AV-scan
# variance); importing a chaos module is itself normally well ahead of the
# fault window a scenario opens, so this absorbs that variance outside of
# any timing-sensitive path. start() still calls _shared_verify_ssl_context()
# synchronously itself (see start() below) as a correctness fallback: if the
# background build hasn't finished yet, start() simply blocks on the same
# lock/cache until it has, it never proceeds with a half-built context.
threading.Thread(target=_shared_verify_ssl_context, daemon=True, name="load-amplifier-ssl-warmup").start()

# Controller-level hard ceilings, independent of whatever a scenario file
# declares -- even a mis-authored `concurrency`/`duration_seconds` above
# these can never actually be applied. Chosen to stay well within a single
# developer machine's capacity (a handful of OS threads doing blocking HTTP
# calls, not a load-testing tool) while comfortably exceeding what a
# 0.5-CPU-limited container can drain instantly.
ABSOLUTE_MAX_CONCURRENCY = 40
ABSOLUTE_MAX_DURATION_SECONDS = 300.0
DEFAULT_REQUEST_TIMEOUT_SECONDS = 2.0
DEFAULT_JOIN_TIMEOUT_SECONDS = 5.0


class LoadAmplifierSafetyError(ValueError):
    """Raised when a caller requests a concurrency/duration outside this
    module's hardcoded absolute ceilings."""


class BoundedConcurrentLoadAmplifier:
    """Runs `concurrency` daemon threads, each in a tight blocking-HTTP-GET
    loop against `base_url + path`, until `stop()` is called or
    `duration_seconds` elapses (whichever comes first). Every request
    outcome (success/error) is counted, never logged with full response
    bodies -- this is a load shape generator, not an evidence source."""

    def __init__(
        self,
        *,
        base_url: str,
        path: str,
        concurrency: int,
        duration_seconds: float,
        request_timeout_seconds: float = DEFAULT_REQUEST_TIMEOUT_SECONDS,
    ):
        if not (0 < concurrency <= ABSOLUTE_MAX_CONCURRENCY):
            raise LoadAmplifierSafetyError(
                f"concurrency must be in (0, {ABSOLUTE_MAX_CONCURRENCY}], got {concurrency}"
            )
        if not (0 < duration_seconds <= ABSOLUTE_MAX_DURATION_SECONDS):
            raise LoadAmplifierSafetyError(
                f"duration_seconds must be in (0, {ABSOLUTE_MAX_DURATION_SECONDS}], got {duration_seconds}"
            )
        if not (0 < request_timeout_seconds <= 30.0):
            raise LoadAmplifierSafetyError(f"request_timeout_seconds must be in (0, 30], got {request_timeout_seconds}")

        self._base_url = base_url.rstrip("/")
        self._path = path if path.startswith("/") else f"/{path}"
        self._concurrency = concurrency
        self._duration_seconds = duration_seconds
        self._request_timeout_seconds = request_timeout_seconds

        self._stop_event = threading.Event()
        self._threads: list[threading.Thread] = []
        self._lock = threading.Lock()
        self._request_count = 0
        self._error_count = 0
        self._started = False
        self._stopped = False

    def _worker(self, deadline: float) -> None:
        url = f"{self._base_url}{self._path}"
        # Reuse one process-wide SSL context (see _shared_verify_ssl_context()
        # below) instead of letting httpx.Client() build a fresh one per
        # worker thread. Verification behavior is unchanged (same default
        # certifi trust store); only the redundant, repeated construction
        # cost is removed. Building a fresh context per Client() was observed
        # on this environment to take 1-2+ seconds each (certificate-store
        # load), which with several concurrent workers left a short-duration
        # amplifier run with zero completed requests before any client had
        # even finished constructing.
        with httpx.Client(timeout=self._request_timeout_seconds, verify=_shared_verify_ssl_context()) as client:
            while not self._stop_event.is_set() and time.monotonic() < deadline:
                try:
                    client.get(url)
                    with self._lock:
                        self._request_count += 1
                except httpx.HTTPError:
                    with self._lock:
                        self._error_count += 1

    def start(self) -> None:
        if self._started:
            raise RuntimeError("BoundedConcurrentLoadAmplifier.start() called twice")
        self._started = True
        # Warm the shared SSL context synchronously, before any worker
        # thread starts, so the one-time trust-store build cost is paid
        # once here rather than racing every spawned worker's first
        # request against however long that build happens to take.
        _shared_verify_ssl_context()
        deadline = time.monotonic() + self._duration_seconds
        for _ in range(self._concurrency):
            thread = threading.Thread(target=self._worker, args=(deadline,), daemon=True)
            thread.start()
            self._threads.append(thread)

    def stop(self, *, join_timeout_seconds: float = DEFAULT_JOIN_TIMEOUT_SECONDS) -> None:
        """Idempotent-safe: calling stop() before start(), or twice, is a
        no-op rather than an error -- mirrors the restore-in-finally
        guarantee every other controller cleanup path already provides."""
        if self._stopped or not self._started:
            self._stopped = True
            return
        self._stopped = True
        self._stop_event.set()
        for thread in self._threads:
            thread.join(timeout=join_timeout_seconds)

    def summary(self) -> dict:
        with self._lock:
            return {
                "concurrency": self._concurrency,
                "duration_seconds": self._duration_seconds,
                "request_count": self._request_count,
                "error_count": self._error_count,
            }
