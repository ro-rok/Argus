"""Test fixtures for the ARGUS M8.2 testbed's own service unit tests.

Deliberately independent of backend/tests -- these exercise the testbed's
FastAPI apps directly (TestClient) or as real in-process HTTP servers
(uvicorn in a background thread) so checkout-service's real dependency call
to payment-service can be tested without Docker. No import of backend/app,
backend/evaluations, or backend/chaos.
"""

import contextlib
import sys
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from fastapi import FastAPI

TESTBED_DIR = Path(__file__).resolve().parents[1]
if str(TESTBED_DIR) not in sys.path:
    sys.path.insert(0, str(TESTBED_DIR))


@contextlib.contextmanager
def run_app_in_thread(app: FastAPI, port: int):
    """Runs a real uvicorn server for `app` on 127.0.0.1:port in a daemon
    thread, yields its base URL, and shuts it down on exit."""
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 5.0
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    if not server.started:
        raise RuntimeError(f"test server on port {port} did not start in time")
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)


@pytest.fixture
def run_app_in_thread_factory():
    """Exposes run_app_in_thread as a fixture so test modules don't need a
    cross-file `tests.*` import (testbed/tests has no __init__.py)."""
    return run_app_in_thread


@pytest.fixture
def free_port_factory():
    """Returns a callable that hands out distinct local ports for
    in-thread test servers, starting from a fixed base to keep test runs
    deterministic."""
    counter = {"next": 18080}

    def _next_port() -> int:
        port = counter["next"]
        counter["next"] += 1
        return port

    return _next_port
