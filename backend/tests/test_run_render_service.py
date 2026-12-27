"""M11 correction pass: focused tests for the combined Render launcher's
supervision logic (backend/scripts/run_render_service.py). Every child
process spawned here is a trivial stand-in `python -c "..."` command, never
the real uvicorn/arq commands and never real Mongo/Redis/Groq/OpenAI
infrastructure -- this only proves the supervisor's process-lifecycle
behavior, not the application it will eventually supervise in production.
"""

from __future__ import annotations

import importlib.util
import signal
import sys
import time
from pathlib import Path
from unittest.mock import Mock

import pytest

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "run_render_service.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("run_render_service", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


run_render_service = _load_module()


def sleep_command(seconds: float = 30.0) -> list[str]:
    return [sys.executable, "-c", f"import time; time.sleep({seconds})"]


def exit_command(code: int) -> list[str]:
    return [sys.executable, "-c", f"import sys; sys.exit({code})"]


def test_start_launches_both_children_via_injected_popen():
    fake_popen = Mock(side_effect=[Mock(name="api_proc"), Mock(name="worker_proc")])
    supervisor = run_render_service.ServiceSupervisor(
        [("api", ["fake", "api"]), ("worker", ["fake", "worker"])],
        popen=fake_popen,
    )
    supervisor.start()
    assert fake_popen.call_count == 2
    fake_popen.assert_any_call(["fake", "api"])
    fake_popen.assert_any_call(["fake", "worker"])
    assert set(supervisor._procs.keys()) == {"api", "worker"}


@pytest.mark.parametrize("redis_url, expected", [("", ["api"]), ("redis://example:6379", ["api", "worker"])])
def test_worker_is_started_only_when_redis_is_configured(monkeypatch, redis_url, expected):
    """Without Redis the worker exits at once, which would take the API down too."""
    started = {}

    class FakeSupervisor:
        def __init__(self, children):
            started["names"] = [name for name, _ in children]

        def start(self):
            pass

        def run(self):
            return 0

    monkeypatch.setattr(run_render_service, "ServiceSupervisor", FakeSupervisor)
    monkeypatch.setenv("REDIS_URL", redis_url)

    assert run_render_service.main() == 0
    assert started["names"] == expected


def test_unexpected_api_exit_terminates_worker_and_returns_nonzero():
    supervisor = run_render_service.ServiceSupervisor([
        ("api", exit_command(7)),
        ("worker", sleep_command()),
    ])
    supervisor.start()
    exit_code = supervisor.run()

    assert exit_code == 7
    assert supervisor._procs["worker"].poll() is not None, "worker must not remain running after api exits unexpectedly"


def test_unexpected_worker_exit_terminates_api_and_returns_nonzero():
    supervisor = run_render_service.ServiceSupervisor([
        ("api", sleep_command()),
        ("worker", exit_command(3)),
    ])
    supervisor.start()
    exit_code = supervisor.run()

    assert exit_code == 3
    assert supervisor._procs["api"].poll() is not None, "api must not remain running after worker exits unexpectedly"


def test_sigterm_is_forwarded_to_both_children():
    api_proc = Mock()
    api_proc.poll.return_value = None
    worker_proc = Mock()
    worker_proc.poll.return_value = None

    supervisor = run_render_service.ServiceSupervisor([("api", []), ("worker", [])], popen=Mock())
    supervisor._procs = {"api": api_proc, "worker": worker_proc}

    supervisor.terminate_all(signal.SIGTERM, None)

    api_proc.terminate.assert_called_once()
    worker_proc.terminate.assert_called_once()
    assert supervisor._shutting_down is True


def test_no_orphan_child_remains_after_clean_shutdown():
    supervisor = run_render_service.ServiceSupervisor([
        ("api", sleep_command()),
        ("worker", sleep_command()),
    ])
    supervisor.start()

    # Simulate this launcher receiving SIGTERM from Render, from a
    # background thread, the way the OS would deliver it asynchronously
    # mid-poll-loop -- run() must still return promptly with both children
    # reaped, not merely terminated-but-unwaited.
    import threading

    def _send_shutdown():
        time.sleep(0.3)
        supervisor.terminate_all(signal.SIGTERM, None)

    threading.Thread(target=_send_shutdown, daemon=True).start()
    exit_code = supervisor.run()

    assert exit_code == 0
    for name, proc in supervisor._procs.items():
        assert proc.poll() is not None, f"{name} must be reaped (no orphan) after clean shutdown"
