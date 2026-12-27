"""The Render start command serves the API on the port Render gives, and nothing else."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_render_service.py"


def _load():
    spec = importlib.util.spec_from_file_location("run_render_service", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_api_listens_on_the_given_port(monkeypatch):
    launcher = _load()
    started: list[list[str]] = []
    monkeypatch.setenv("PORT", "12345")
    monkeypatch.setattr(launcher.os, "execv", lambda _path, command: started.append(command))

    launcher.main()

    assert started == [[sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "12345"]]
