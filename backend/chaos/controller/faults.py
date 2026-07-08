"""M8.4 per-fault-type drivers.

Each driver is a small, closed set of functions (`detect_active`,
`cleanup_active`, `inject`, `restore`) operating through a `DockerClient`
(chaos.controller.docker_client) against exactly one already-safety-checked
target container. No driver ever bakes a fault hook into the testbed's own
application code (testbed/payment_service, testbed/catalog_service) -- every
fault is driven purely externally, via container-level signals or an
in-container external tool (`tc`, `stress-ng`), matching testbed/README.md's
explicit statement that payment-service has "no fault-injection hook of any
kind."

Fault mechanisms:
  - process_termination: `docker kill` after temporarily disabling the
    container's `unless-stopped` restart policy (compose default), so the
    container does not auto-restart out from under a bounded experiment.
  - latency_injection: `tc qdisc ... netem delay` on the container's single
    bridge-network interface (always `eth0` -- every testbed container has
    exactly one network attached, so Docker's deterministic first-interface
    naming applies). Requires NET_ADMIN + iproute2, added to
    testbed/docker-compose.yml / testbed/payment_service/Dockerfile
    specifically for M8.4.
  - resource_pressure: a detached, self-timeout-bounded `stress-ng --cpu`
    process, explicitly stopped at RESTORE regardless of its own timeout.
"""

from __future__ import annotations

from typing import Protocol

from chaos.controller.docker_client import DockerClient
from chaos.controller.safety import assert_action_allowed
from chaos.schemas import ChaosScenario

PRIMARY_INTERFACE = "eth0"

# Controller-level hard ceiling, independent of whatever any scenario file
# declares -- even a future scenario with a mis-authored safety_cap_percent
# above this can never actually be applied.
ABSOLUTE_MAX_CPU_PRESSURE_PERCENT = 95.0

# Safety margin added on top of the scenario's own duration_seconds for
# stress-ng's *own* --timeout self-destruct -- belt-and-suspenders in case
# the controller process itself crashes before RESTORE ever runs.
STRESS_SELF_TIMEOUT_MARGIN_SECONDS = 15


class FaultDriverError(RuntimeError):
    """Raised by a driver when a fault-management operation fails."""


class FaultDriver(Protocol):
    def detect_active(self, docker: DockerClient, scenario: ChaosScenario) -> bool: ...
    def cleanup_active(self, docker: DockerClient, scenario: ChaosScenario) -> None: ...
    def inject(self, docker: DockerClient, scenario: ChaosScenario) -> None: ...
    def restore(self, docker: DockerClient, scenario: ChaosScenario) -> None: ...


class ProcessTerminationDriver:
    fault_type = "process_termination"

    def detect_active(self, docker: DockerClient, scenario: ChaosScenario) -> bool:
        inspection = docker.inspect(scenario.target_service)
        return not inspection.running

    def cleanup_active(self, docker: DockerClient, scenario: ChaosScenario) -> None:
        if self.detect_active(docker, scenario):
            self.restore(docker, scenario)

    def inject(self, docker: DockerClient, scenario: ChaosScenario) -> None:
        spec = scenario.injection_spec
        assert_action_allowed(self.fault_type, "set_restart_policy")
        docker.set_restart_policy(scenario.target_service, policy="no")
        assert_action_allowed(self.fault_type, "kill")
        docker.kill(scenario.target_service, signal=spec.termination_signal)

    def restore(self, docker: DockerClient, scenario: ChaosScenario) -> None:
        assert_action_allowed(self.fault_type, "start")
        inspection = docker.inspect(scenario.target_service)
        if not inspection.running:
            docker.start(scenario.target_service)
        assert_action_allowed(self.fault_type, "set_restart_policy")
        docker.set_restart_policy(scenario.target_service, policy="unless-stopped")


class LatencyInjectionDriver:
    fault_type = "latency_injection"

    def detect_active(self, docker: DockerClient, scenario: ChaosScenario) -> bool:
        assert_action_allowed(self.fault_type, "tc_show")
        result = docker.exec_run(scenario.target_service, ["tc", "qdisc", "show", "dev", PRIMARY_INTERFACE])
        return "netem" in result.stdout

    def cleanup_active(self, docker: DockerClient, scenario: ChaosScenario) -> None:
        if self.detect_active(docker, scenario):
            self.restore(docker, scenario)

    def inject(self, docker: DockerClient, scenario: ChaosScenario) -> None:
        spec = scenario.injection_spec
        self.cleanup_active(docker, scenario)
        assert_action_allowed(self.fault_type, "tc_add_netem")
        result = docker.exec_run(
            scenario.target_service,
            ["tc", "qdisc", "add", "dev", PRIMARY_INTERFACE, "root", "netem", "delay", f"{spec.injected_latency_ms}ms"],
        )
        if result.exit_code != 0:
            raise FaultDriverError(f"tc qdisc add failed (exit={result.exit_code}): {result.stderr.strip()}")

    def restore(self, docker: DockerClient, scenario: ChaosScenario) -> None:
        assert_action_allowed(self.fault_type, "tc_del_netem")
        result = docker.exec_run(scenario.target_service, ["tc", "qdisc", "del", "dev", PRIMARY_INTERFACE, "root"])
        # exit_code 2 from `tc` means "no qdisc to delete" -- already clean,
        # not a failure (restore must be idempotent/safe to rerun).
        if result.exit_code not in (0, 2):
            raise FaultDriverError(f"tc qdisc del failed (exit={result.exit_code}): {result.stderr.strip()}")


class ResourcePressureDriver:
    fault_type = "resource_pressure"

    def detect_active(self, docker: DockerClient, scenario: ChaosScenario) -> bool:
        assert_action_allowed(self.fault_type, "stress_probe")
        result = docker.exec_run(scenario.target_service, ["pgrep", "-f", "stress-ng"])
        return result.exit_code == 0

    def cleanup_active(self, docker: DockerClient, scenario: ChaosScenario) -> None:
        if self.detect_active(docker, scenario):
            self.restore(docker, scenario)

    def inject(self, docker: DockerClient, scenario: ChaosScenario) -> None:
        spec = scenario.injection_spec
        if spec.resource_type != "cpu":
            raise FaultDriverError(
                f"resource_type {spec.resource_type!r} is not safely supported by this testbed "
                "(only bounded CPU pressure is implemented -- see chaos-003.yaml/testbed/README.md)"
            )
        if spec.safety_cap_percent > ABSOLUTE_MAX_CPU_PRESSURE_PERCENT:
            raise FaultDriverError(
                f"safety_cap_percent {spec.safety_cap_percent} exceeds the controller's hard ceiling "
                f"{ABSOLUTE_MAX_CPU_PRESSURE_PERCENT}"
            )
        self.cleanup_active(docker, scenario)
        assert_action_allowed(self.fault_type, "stress_start")
        self_timeout = spec.duration_seconds + STRESS_SELF_TIMEOUT_MARGIN_SECONDS
        docker.exec_detached(
            scenario.target_service,
            [
                "stress-ng",
                "--cpu",
                "1",
                "--cpu-load",
                str(int(spec.pressure_target_percent)),
                "--timeout",
                f"{self_timeout}s",
            ],
        )

    def restore(self, docker: DockerClient, scenario: ChaosScenario) -> None:
        assert_action_allowed(self.fault_type, "stress_stop")
        result = docker.exec_run(scenario.target_service, ["pkill", "-f", "stress-ng"])
        # exit_code 1 from `pkill` means "no matching process" -- already
        # clean, not a failure.
        if result.exit_code not in (0, 1):
            raise FaultDriverError(f"pkill stress-ng failed (exit={result.exit_code}): {result.stderr.strip()}")


FAULT_DRIVER_REGISTRY: dict[str, FaultDriver] = {
    "process_termination": ProcessTerminationDriver(),
    "latency_injection": LatencyInjectionDriver(),
    "resource_pressure": ResourcePressureDriver(),
}


def get_driver(fault_type: str) -> FaultDriver:
    driver = FAULT_DRIVER_REGISTRY.get(fault_type)
    if driver is None:
        raise FaultDriverError(f"no fault driver registered for fault_type={fault_type!r}")
    return driver
