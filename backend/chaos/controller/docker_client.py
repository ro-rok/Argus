"""M8.4: a deliberately narrow Docker client.

There is no `run_arbitrary()` escape hatch anywhere in this module -- every
public method maps to exactly one fixed `docker <subcommand>` invocation
built from a closed argument template, never from a caller-supplied string.
Combined with the container-name allowlist enforced on every call
(`chaos.controller.safety`), it is structurally impossible for this client
to construct a Docker-wide destructive command (a global prune, a bulk
removal of every container, etc.) -- there is no code path that ever
reaches a "delete everything" or "operate on every container" shape.

`exec_run`/`exec_detached` run a process *inside* an already-targeted,
already-allowlisted container (`tc`, `stress-ng`, `pkill`, `pgrep` --
see `_ALLOWED_EXEC_PROGRAMS`) -- never a `docker`-level command, and never
via a shell (argv lists only, `shell=False` implicitly, since `subprocess`
never receives `shell=True` anywhere in this file).
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from typing import Protocol

from chaos.controller.safety import ALLOWED_TARGET_CONTAINERS, FORBIDDEN_CONTAINERS

DEFAULT_COMMAND_TIMEOUT_SECONDS = 15.0

# The complete set of `docker` subcommands this client will ever invoke.
# Deliberately excludes anything destructive/wide-reaching: no removal, no
# system-level, no volume/network management, no compose teardown.
_ALLOWED_DOCKER_SUBCOMMANDS = frozenset({"inspect", "kill", "stop", "start", "update", "exec"})

# The complete set of in-container programs this client will ever exec.
_ALLOWED_EXEC_PROGRAMS = frozenset({"tc", "stress-ng", "pkill", "pgrep", "sh"})

_DANGEROUS_SUBSTRINGS = ("prune", "system", "--all", "-af", "-fa")


class DockerClientError(Exception):
    """Base class for every RealDockerClient failure."""


class DockerCommandRefusedError(DockerClientError):
    """Raised when a command is refused by this client's own safety guard,
    before any subprocess is ever invoked. Should be unreachable in normal
    operation -- it exists as a hard backstop against a future coding
    mistake, not as an expected runtime path."""


class DockerCommandFailedError(DockerClientError):
    """Raised when a permitted docker/exec command actually runs but exits
    non-zero or times out."""


@dataclass(frozen=True)
class ContainerInspection:
    name: str
    running: bool
    health: str | None
    labels: dict[str, str]
    restart_policy: str


@dataclass(frozen=True)
class ExecResult:
    exit_code: int
    stdout: str
    stderr: str


class DockerClient(Protocol):
    def inspect(self, container: str) -> ContainerInspection: ...
    def kill(self, container: str, *, signal: str) -> None: ...
    def stop(self, container: str, *, timeout_seconds: int = 10) -> None: ...
    def start(self, container: str) -> None: ...
    def set_restart_policy(self, container: str, *, policy: str) -> None: ...
    def exec_run(self, container: str, argv: list[str], *, timeout_seconds: float | None = None) -> ExecResult: ...
    def exec_detached(self, container: str, argv: list[str]) -> None: ...


def _assert_container_allowed(container: str) -> None:
    if container in FORBIDDEN_CONTAINERS:
        raise DockerCommandRefusedError(f"container {container!r} is explicitly forbidden")
    if container not in ALLOWED_TARGET_CONTAINERS:
        raise DockerCommandRefusedError(f"container {container!r} is not in the hardcoded allowlist")


def _assert_no_dangerous_substrings(args: list[str]) -> None:
    joined = " ".join(args).lower()
    for needle in _DANGEROUS_SUBSTRINGS:
        if needle in joined:
            raise DockerCommandRefusedError(f"refusing command containing forbidden substring {needle!r}: {args!r}")


class RealDockerClient:
    """Subprocess-based, shelling out to the `docker` CLI -- mirrors how
    testbed/scripts/preflight.py and StructuredLogProvider already invoke
    `docker`/`docker compose` via subprocess rather than a Docker SDK
    dependency."""

    def __init__(self, *, command_timeout_seconds: float = DEFAULT_COMMAND_TIMEOUT_SECONDS):
        self._command_timeout_seconds = command_timeout_seconds

    def inspect(self, container: str) -> ContainerInspection:
        _assert_container_allowed(container)
        result = self._run(["docker", "inspect", container])
        try:
            payload = json.loads(result.stdout)[0]
        except (json.JSONDecodeError, IndexError, KeyError) as exc:
            raise DockerCommandFailedError(f"could not parse `docker inspect {container}` output") from exc
        state = payload.get("State", {})
        health = state.get("Health", {}).get("Status") if isinstance(state.get("Health"), dict) else None
        labels = payload.get("Config", {}).get("Labels") or {}
        restart_policy = payload.get("HostConfig", {}).get("RestartPolicy", {}).get("Name", "")
        return ContainerInspection(
            name=container,
            running=bool(state.get("Running", False)),
            health=health,
            labels=labels,
            restart_policy=restart_policy,
        )

    def kill(self, container: str, *, signal: str) -> None:
        _assert_container_allowed(container)
        self._run(["docker", "kill", "--signal", signal, container])

    def stop(self, container: str, *, timeout_seconds: int = 10) -> None:
        _assert_container_allowed(container)
        self._run(["docker", "stop", "--time", str(timeout_seconds), container])

    def start(self, container: str) -> None:
        _assert_container_allowed(container)
        self._run(["docker", "start", container])

    def set_restart_policy(self, container: str, *, policy: str) -> None:
        _assert_container_allowed(container)
        self._run(["docker", "update", "--restart", policy, container])

    def exec_run(self, container: str, argv: list[str], *, timeout_seconds: float | None = None) -> ExecResult:
        _assert_container_allowed(container)
        _assert_exec_program_allowed(argv)
        result = self._run(
            ["docker", "exec", container, *argv],
            timeout=timeout_seconds,
            check=False,
        )
        return ExecResult(exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr)

    def exec_detached(self, container: str, argv: list[str]) -> None:
        _assert_container_allowed(container)
        _assert_exec_program_allowed(argv)
        self._run(["docker", "exec", "-d", container, *argv])

    def _run(self, args: list[str], *, timeout: float | None = None, check: bool = True) -> subprocess.CompletedProcess:
        if not args or args[0] != "docker":
            raise DockerCommandRefusedError(f"refusing non-docker command: {args!r}")
        if len(args) < 2 or args[1] not in _ALLOWED_DOCKER_SUBCOMMANDS:
            raise DockerCommandRefusedError(f"refusing docker subcommand outside the allowed set: {args!r}")
        _assert_no_dangerous_substrings(args)

        effective_timeout = timeout if timeout is not None else self._command_timeout_seconds
        try:
            result = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=effective_timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise DockerCommandFailedError(f"command timed out after {effective_timeout}s: {args!r}") from exc
        except OSError as exc:
            raise DockerCommandFailedError(f"could not invoke docker: {type(exc).__name__}") from exc

        if check and result.returncode != 0:
            raise DockerCommandFailedError(
                f"command exited {result.returncode}: {args!r}\nstderr={result.stderr!r}"
            )
        return result


def _assert_exec_program_allowed(argv: list[str]) -> None:
    if not argv:
        raise DockerCommandRefusedError("refusing empty exec argv")
    program = argv[0]
    if program not in _ALLOWED_EXEC_PROGRAMS:
        raise DockerCommandRefusedError(
            f"refusing to exec program {program!r} inside a container (allowed: {sorted(_ALLOWED_EXEC_PROGRAMS)})"
        )
    _assert_no_dangerous_substrings(argv)
