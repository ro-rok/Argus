"""M8.4 offline tests for the chaos CLI entrypoint (backend/chaos/cli.py)."""

import subprocess

import pytest

from chaos import cli


def _fail_if_docker_invoked(monkeypatch):
    def fail(args, **kwargs):
        raise AssertionError(f"subprocess.run must never be invoked in this test: {args!r}")

    monkeypatch.setattr(subprocess, "run", fail)


def test_list_scenarios_prints_known_ids_and_touches_no_docker(monkeypatch, capsys):
    _fail_if_docker_invoked(monkeypatch)
    exit_code = cli.main(["--list-scenarios"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "chaos-001" in captured.out
    assert "chaos-002" in captured.out
    assert "chaos-003" in captured.out


def test_missing_scenario_id_without_list_flag_errors(capsys):
    exit_code = cli.main([])
    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--scenario-id" in captured.err


def test_unknown_scenario_id_is_rejected_before_any_docker_call(monkeypatch, capsys):
    _fail_if_docker_invoked(monkeypatch)
    exit_code = cli.main(["--scenario-id", "chaos-999"])
    captured = capsys.readouterr()

    assert exit_code == 2
    assert "chaos-999" in captured.err


def test_dry_run_makes_zero_docker_calls_and_exits_zero(monkeypatch, capsys):
    _fail_if_docker_invoked(monkeypatch)
    monkeypatch.setenv("METRICS_PROVIDER", "mock")
    monkeypatch.setenv("LOG_PROVIDER", "mock")

    exit_code = cli.main(["--scenario-id", "chaos-001", "--dry-run"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert '"dry_run": true' in captured.out
    assert '"final_status": "dry_run_completed"' in captured.out
