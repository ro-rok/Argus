"""M8.4 hardcoded safety allowlists and validation helpers.

Every check here is defense in depth on top of what `chaos.schemas` already
enforces at scenario-load time (e.g. `target_service` must already appear in
`scenario.safety_allowlisted_services`, per
`ChaosScenario._target_service_is_safety_allowlisted`). The controller never
trusts a scenario file alone -- it re-validates against a hardcoded set that
does not change just because a YAML file changes.
"""

from __future__ import annotations

# The only containers this controller may ever target, matching exactly the
# three committed scenarios' `target_service` values (chaos-001/002:
# payment-service, chaos-003: product-catalog-service). Adding a new
# eligible target requires touching this constant explicitly, not just
# adding a YAML file.
ALLOWED_TARGET_CONTAINERS: frozenset[str] = frozenset({"payment-service", "product-catalog-service"})

# Containers that must never be targeted, regardless of what any scenario
# file says -- the ARGUS production API/worker, its datastores, and every
# other testbed container not eligible as a fault target.
FORBIDDEN_CONTAINERS: frozenset[str] = frozenset(
    {
        "argus-api",
        "argus-worker",
        "mongo",
        "mongodb",
        "redis",
        "prometheus",
        "gateway",
        "checkout-service",
        "load-generator",
    }
)

REQUIRED_TESTBED_LABEL_KEY = "argus.testbed"
REQUIRED_TESTBED_LABEL_VALUE = "true"

# Fault-type -> the closed set of controller-internal action names it may
# perform. These are not docker subcommands themselves (see docker_client.py
# for the further-restricted docker-level allowlist) -- they identify which
# fault.py driver function may run for a given fault_type.
ALLOWED_ACTIONS_BY_FAULT_TYPE: dict[str, frozenset[str]] = {
    "process_termination": frozenset({"kill", "stop", "start", "set_restart_policy"}),
    "latency_injection": frozenset({"tc_add_netem", "tc_del_netem", "tc_show"}),
    "resource_pressure": frozenset({"stress_start", "stress_stop", "stress_probe"}),
}


class UnsafeChaosTargetError(ValueError):
    """Raised whenever a target container fails any safety check -- not in
    the hardcoded allowlist, explicitly forbidden, or missing the required
    testbed label."""


class UnsupportedChaosActionError(ValueError):
    """Raised when an action name outside ALLOWED_ACTIONS_BY_FAULT_TYPE is
    requested for a given fault_type."""


class UnknownScenarioIdError(KeyError):
    """Raised when a caller requests a scenario_id that does not exist in
    the frozen M8.1 registry."""


def assert_target_container_is_safe(container: str, *, scenario_safety_allowlist: list[str]) -> None:
    """Raises UnsafeChaosTargetError unless `container` passes every layer:
    hardcoded allowlist membership, not in the hardcoded forbidden set, and
    present in the scenario's own `safety_allowlisted_services`."""
    if container in FORBIDDEN_CONTAINERS:
        raise UnsafeChaosTargetError(f"container {container!r} is explicitly forbidden and can never be targeted")
    if container not in ALLOWED_TARGET_CONTAINERS:
        raise UnsafeChaosTargetError(
            f"container {container!r} is not in the hardcoded target allowlist {sorted(ALLOWED_TARGET_CONTAINERS)}"
        )
    if container not in scenario_safety_allowlist:
        raise UnsafeChaosTargetError(
            f"container {container!r} is not in this scenario's safety_allowlisted_services {scenario_safety_allowlist}"
        )


def assert_action_allowed(fault_type: str, action: str) -> None:
    allowed = ALLOWED_ACTIONS_BY_FAULT_TYPE.get(fault_type)
    if allowed is None:
        raise UnsupportedChaosActionError(f"unknown fault_type {fault_type!r}")
    if action not in allowed:
        raise UnsupportedChaosActionError(
            f"action {action!r} is not allowed for fault_type {fault_type!r} (allowed: {sorted(allowed)})"
        )


def assert_testbed_label_present(container: str, labels: dict[str, str]) -> None:
    if labels.get(REQUIRED_TESTBED_LABEL_KEY) != REQUIRED_TESTBED_LABEL_VALUE:
        raise UnsafeChaosTargetError(
            f"container {container!r} is missing the required label "
            f"{REQUIRED_TESTBED_LABEL_KEY}={REQUIRED_TESTBED_LABEL_VALUE!r} (got {labels!r})"
        )
