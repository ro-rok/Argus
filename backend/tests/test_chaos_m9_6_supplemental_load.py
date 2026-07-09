"""M9.6 offline tests: SupplementalLoadProfile schema bounds,
BoundedConcurrentLoadAmplifier safety/lifecycle, and ChaosController.run()'s
wiring of both -- proving the additive chaos-003 repair never touches
chaos-001/002's behavior, dry-run makes zero HTTP calls, and cleanup is
deterministic. The amplifier's own HTTP tests use a local stdlib
http.server thread on localhost -- no Docker, no real testbed, no external
network."""

from __future__ import annotations

import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from pydantic import ValidationError

from chaos.controller.load_amplifier import (
    ABSOLUTE_MAX_CONCURRENCY,
    ABSOLUTE_MAX_DURATION_SECONDS,
    BoundedConcurrentLoadAmplifier,
    LoadAmplifierSafetyError,
)
from chaos.controller.runner import ChaosController
from chaos.registry import load_all_scenarios
from chaos.schemas import ChaosScenario, SupplementalLoadProfile
from tests.chaos_controller_fakes import FakeDockerClient, FakeLogProvider, FakeMetricsProvider

SCENARIOS = load_all_scenarios()


# ---------------------------------------------------------------------------
# Schema: SupplementalLoadProfile bounds + backward compatibility
# ---------------------------------------------------------------------------


def test_supplemental_load_profile_accepts_valid_values():
    profile = SupplementalLoadProfile(target_path="/products/sku-001", concurrency=40, request_timeout_seconds=2.0)
    assert profile.concurrency == 40


def test_supplemental_load_profile_rejects_concurrency_over_40():
    with pytest.raises(ValidationError):
        SupplementalLoadProfile(target_path="/products/sku-001", concurrency=41, request_timeout_seconds=2.0)


def test_supplemental_load_profile_rejects_zero_or_negative_concurrency():
    with pytest.raises(ValidationError):
        SupplementalLoadProfile(target_path="/products/sku-001", concurrency=0, request_timeout_seconds=2.0)


def test_supplemental_load_profile_rejects_request_timeout_out_of_bounds():
    with pytest.raises(ValidationError):
        SupplementalLoadProfile(target_path="/products/sku-001", concurrency=10, request_timeout_seconds=31.0)


def test_chaos_001_and_002_have_no_supplemental_load_profile():
    """Backward compatibility: the additive field defaults to None and the
    two pre-existing scenarios don't declare it."""
    assert SCENARIOS["chaos-001"].supplemental_load_profile is None
    assert SCENARIOS["chaos-002"].supplemental_load_profile is None


def test_chaos_003_declares_a_bounded_supplemental_load_profile():
    profile = SCENARIOS["chaos-003"].supplemental_load_profile
    assert profile is not None
    assert 0 < profile.concurrency <= ABSOLUTE_MAX_CONCURRENCY


# ---------------------------------------------------------------------------
# BoundedConcurrentLoadAmplifier: safety ceilings, independent of schema
# ---------------------------------------------------------------------------


def test_amplifier_rejects_concurrency_above_absolute_ceiling():
    with pytest.raises(LoadAmplifierSafetyError):
        BoundedConcurrentLoadAmplifier(
            base_url="http://localhost:1", path="/x", concurrency=ABSOLUTE_MAX_CONCURRENCY + 1, duration_seconds=5.0
        )


def test_amplifier_rejects_duration_above_absolute_ceiling():
    with pytest.raises(LoadAmplifierSafetyError):
        BoundedConcurrentLoadAmplifier(
            base_url="http://localhost:1", path="/x", concurrency=1, duration_seconds=ABSOLUTE_MAX_DURATION_SECONDS + 1
        )


def test_amplifier_rejects_zero_concurrency():
    with pytest.raises(LoadAmplifierSafetyError):
        BoundedConcurrentLoadAmplifier(base_url="http://localhost:1", path="/x", concurrency=0, duration_seconds=5.0)


def test_amplifier_stop_before_start_is_a_safe_noop():
    amp = BoundedConcurrentLoadAmplifier(base_url="http://localhost:1", path="/x", concurrency=2, duration_seconds=5.0)
    amp.stop()  # must not raise
    assert amp.summary()["request_count"] == 0


# ---------------------------------------------------------------------------
# BoundedConcurrentLoadAmplifier: real (local, stdlib) HTTP lifecycle
# ---------------------------------------------------------------------------


class _OkHandler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802 -- http.server's required method name
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, format, *args):  # noqa: A002 -- silence stdlib server logging
        pass


@pytest.fixture()
def local_http_server():
    server = HTTPServer(("127.0.0.1", 0), _OkHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        thread.join(timeout=5.0)


def test_amplifier_start_generates_concurrent_requests_and_stop_is_deterministic(local_http_server):
    port = local_http_server.server_address[1]
    amp = BoundedConcurrentLoadAmplifier(
        base_url=f"http://127.0.0.1:{port}", path="/x", concurrency=5, duration_seconds=10.0, request_timeout_seconds=2.0
    )
    amp.start()
    time.sleep(0.5)
    amp.stop(join_timeout_seconds=5.0)

    summary = amp.summary()
    assert summary["request_count"] > 0
    assert summary["error_count"] == 0

    count_after_stop = amp.summary()["request_count"]
    time.sleep(0.3)
    assert amp.summary()["request_count"] == count_after_stop  # no more requests after stop()


def test_amplifier_start_twice_raises():
    amp = BoundedConcurrentLoadAmplifier(base_url="http://localhost:1", path="/x", concurrency=1, duration_seconds=1.0)
    amp.start()
    try:
        with pytest.raises(RuntimeError):
            amp.start()
    finally:
        amp.stop()


# ---------------------------------------------------------------------------
# ChaosController.run() wiring: dry-run isolation, real-run start/stop,
# chaos-001/002 unaffected
# ---------------------------------------------------------------------------


class _FakeClock:
    def __init__(self, start: float = 0.0):
        self.now = start

    def sleep(self, seconds: float) -> None:
        self.now += seconds

    def monotonic(self) -> float:
        return self.now


class _FakeAmplifier:
    """Records start()/stop() calls without any real HTTP traffic --
    substituted for chaos.controller.runner.BoundedConcurrentLoadAmplifier
    via monkeypatch so these tests never make a real network call."""

    instances: list["_FakeAmplifier"] = []

    def __init__(self, *, base_url, path, concurrency, duration_seconds, request_timeout_seconds):
        self.base_url = base_url
        self.path = path
        self.concurrency = concurrency
        self.duration_seconds = duration_seconds
        self.request_timeout_seconds = request_timeout_seconds
        self.started = False
        self.stopped = False
        _FakeAmplifier.instances.append(self)

    def start(self) -> None:
        self.started = True

    def stop(self, *, join_timeout_seconds: float = 5.0) -> None:
        self.stopped = True

    def summary(self) -> dict:
        return {"concurrency": self.concurrency, "duration_seconds": self.duration_seconds, "request_count": 42, "error_count": 0}


@pytest.fixture(autouse=True)
def _reset_fake_amplifier_instances():
    _FakeAmplifier.instances.clear()
    yield
    _FakeAmplifier.instances.clear()


def _satisfied_metrics_provider_for(service: str, semantic: str, value: float = 999.0) -> FakeMetricsProvider:
    return FakeMetricsProvider({(service, semantic): [value] * 20})


def _chaos_003_satisfied_provider() -> FakeMetricsProvider:
    return FakeMetricsProvider(
        {
            ("product-catalog-service", "latency"): [999.0] * 30,
        }
    )


def test_dry_run_never_constructs_or_starts_the_amplifier(monkeypatch):
    monkeypatch.setattr("chaos.controller.runner.BoundedConcurrentLoadAmplifier", _FakeAmplifier)
    controller = ChaosController(docker=FakeDockerClient(), metrics_provider=_chaos_003_satisfied_provider(), log_provider=FakeLogProvider())
    clock = _FakeClock()
    record = controller.run(SCENARIOS["chaos-003"], dry_run=True, sleep_fn=clock.sleep, clock_fn=clock.monotonic)

    assert record.final_status == "dry_run_completed"
    assert _FakeAmplifier.instances == []
    assert record.supplemental_load_summary is None


def test_real_run_starts_and_stops_amplifier_and_records_summary(monkeypatch):
    monkeypatch.setattr("chaos.controller.runner.BoundedConcurrentLoadAmplifier", _FakeAmplifier)
    monkeypatch.setattr(
        "chaos.controller.runner.build_load_amplifier_base_url", lambda service: "http://localhost:8081"
    )
    controller = ChaosController(docker=FakeDockerClient(), metrics_provider=_chaos_003_satisfied_provider(), log_provider=FakeLogProvider())
    clock = _FakeClock()

    record = controller.run(SCENARIOS["chaos-003"], dry_run=False, sleep_fn=clock.sleep, clock_fn=clock.monotonic)

    assert len(_FakeAmplifier.instances) == 1
    fake = _FakeAmplifier.instances[0]
    assert fake.started is True
    assert fake.stopped is True
    assert fake.path == "/products/sku-001"
    assert fake.concurrency == SCENARIOS["chaos-003"].supplemental_load_profile.concurrency
    assert record.supplemental_load_summary == fake.summary()


def test_amplifier_stopped_even_when_wait_for_signal_times_out(monkeypatch):
    """Cleanup must be unconditional -- even if the fault signal never
    arrives, the amplifier must still be stopped (deterministic cleanup,
    mirroring restore-in-finally)."""
    monkeypatch.setattr("chaos.controller.runner.BoundedConcurrentLoadAmplifier", _FakeAmplifier)
    monkeypatch.setattr(
        "chaos.controller.runner.build_load_amplifier_base_url", lambda service: "http://localhost:8081"
    )
    never_satisfied = FakeMetricsProvider({("product-catalog-service", "latency"): [0.0]})
    controller = ChaosController(docker=FakeDockerClient(), metrics_provider=never_satisfied, log_provider=FakeLogProvider())
    clock = _FakeClock()

    record = controller.run(
        SCENARIOS["chaos-003"], dry_run=False, expected_signal_timeout_seconds=10, sleep_fn=clock.sleep, clock_fn=clock.monotonic
    )

    assert record.final_status == "failed"
    fake = _FakeAmplifier.instances[0]
    assert fake.stopped is True


def test_chaos_001_run_is_completely_unaffected_by_the_amplifier_addition(monkeypatch):
    """chaos-001 declares no supplemental_load_profile -- the amplifier must
    never be constructed for it, proving isolation from the chaos-003-only
    addition."""
    monkeypatch.setattr("chaos.controller.runner.BoundedConcurrentLoadAmplifier", _FakeAmplifier)
    controller = ChaosController(
        docker=FakeDockerClient(),
        metrics_provider=_satisfied_metrics_provider_for("checkout-service", "error_rate", 45.0),
        log_provider=FakeLogProvider(),
    )
    clock = _FakeClock()
    record = controller.run(SCENARIOS["chaos-001"], dry_run=False, sleep_fn=clock.sleep, clock_fn=clock.monotonic)

    assert _FakeAmplifier.instances == []
    assert record.supplemental_load_summary is None
