"""M8.4 offline tests for RealDockerClient's closed command surface.

No real `docker` binary is invoked -- `subprocess.run` is monkeypatched
throughout, so these tests exercise the *guard* logic (which commands this
client is willing to construct) independent of Docker actually being
available.
"""

import json
import subprocess

import pytest

from chaos.controller.docker_client import (
    DockerCommandFailedError,
    DockerCommandRefusedError,
    RealDockerClient,
)


class _FakeCompletedProcess:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_inspect_parses_running_health_labels(monkeypatch):
    payload = [
        {
            "State": {"Running": True, "Health": {"Status": "healthy"}},
            "Config": {"Labels": {"argus.testbed": "true", "argus.chaos-eligible": "true"}},
            "HostConfig": {"RestartPolicy": {"Name": "unless-stopped"}},
        }
    ]
    captured = {}

    def fake_run(args, **kwargs):
        captured["args"] = args
        return _FakeCompletedProcess(returncode=0, stdout=json.dumps(payload))

    monkeypatch.setattr(subprocess, "run", fake_run)
    client = RealDockerClient()
    result = client.inspect("payment-service")

    assert captured["args"] == ["docker", "inspect", "payment-service"]
    assert result.running is True
    assert result.health == "healthy"
    assert result.labels == {"argus.testbed": "true", "argus.chaos-eligible": "true"}
    assert result.restart_policy == "unless-stopped"


def test_refuses_container_not_in_hardcoded_allowlist(monkeypatch):
    def fail_if_called(args, **kwargs):
        raise AssertionError(f"subprocess.run must never be invoked for a disallowed container: {args!r}")

    monkeypatch.setattr(subprocess, "run", fail_if_called)
    client = RealDockerClient()

    with pytest.raises(DockerCommandRefusedError):
        client.inspect("mongo")
    with pytest.raises(DockerCommandRefusedError):
        client.kill("redis", signal="SIGKILL")
    with pytest.raises(DockerCommandRefusedError):
        client.start("argus-api")
    with pytest.raises(DockerCommandRefusedError):
        client.stop("prometheus")


def test_refuses_exec_program_outside_allowlist(monkeypatch):
    def fail_if_called(args, **kwargs):
        raise AssertionError("subprocess.run must never be invoked for a disallowed exec program")

    monkeypatch.setattr(subprocess, "run", fail_if_called)
    client = RealDockerClient()
    with pytest.raises(DockerCommandRefusedError):
        client.exec_run("payment-service", ["curl", "http://evil.example/"])
    with pytest.raises(DockerCommandRefusedError):
        client.exec_run("payment-service", ["rm", "-rf", "/"])


def test_run_guard_refuses_non_docker_command():
    client = RealDockerClient()
    with pytest.raises(DockerCommandRefusedError):
        client._run(["rm", "-rf", "/"])


def test_run_guard_refuses_docker_subcommand_outside_allowlist():
    client = RealDockerClient()
    with pytest.raises(DockerCommandRefusedError):
        client._run(["docker", "rm", "-f", "payment-service"])
    with pytest.raises(DockerCommandRefusedError):
        client._run(["docker", "system", "prune", "-a", "-f"])
    with pytest.raises(DockerCommandRefusedError):
        client._run(["docker", "compose", "down", "-v"])


def test_run_guard_refuses_dangerous_substrings_even_under_an_allowed_subcommand():
    client = RealDockerClient()
    # "docker exec" is an allowed subcommand, but a hypothetical future bug
    # trying to smuggle a dangerous flag through it must still be refused.
    with pytest.raises(DockerCommandRefusedError):
        client._run(["docker", "exec", "payment-service", "sh", "-c", "docker system prune -af"])


def test_no_dangerous_command_is_ever_actually_invoked_across_the_full_public_api(monkeypatch):
    captured = []

    def fake_run(args, **kwargs):
        captured.append(args)
        return _FakeCompletedProcess(
            returncode=0, stdout=json.dumps([{"State": {"Running": True}, "Config": {"Labels": {}}, "HostConfig": {"RestartPolicy": {"Name": "unless-stopped"}}}])
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    client = RealDockerClient()
    client.inspect("payment-service")
    client.kill("payment-service", signal="SIGKILL")
    client.stop("payment-service")
    client.start("payment-service")
    client.set_restart_policy("payment-service", policy="unless-stopped")
    client.exec_run("product-catalog-service", ["stress-ng", "--cpu", "1"])
    client.exec_detached("product-catalog-service", ["stress-ng", "--cpu", "1"])

    for args in captured:
        assert args[0] == "docker"
        joined = " ".join(args).lower()
        assert "prune" not in joined
        assert "system" not in args
        assert not (args[1] == "rm")


def test_command_failure_raises_typed_error(monkeypatch):
    def fake_run(args, **kwargs):
        return _FakeCompletedProcess(returncode=1, stdout="", stderr="no such container")

    monkeypatch.setattr(subprocess, "run", fake_run)
    client = RealDockerClient()
    with pytest.raises(DockerCommandFailedError):
        client.start("payment-service")


def test_command_timeout_raises_typed_error(monkeypatch):
    def fake_run(args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=args, timeout=1)

    monkeypatch.setattr(subprocess, "run", fake_run)
    client = RealDockerClient()
    with pytest.raises(DockerCommandFailedError):
        client.start("payment-service")
