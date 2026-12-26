"""Who calls whom, and which services an investigation of one alert must look at.

The declared edges describe the testbed (`testbed/docker-compose.yml`). Edges
seen in the telemetry are added to them, so a dependency that was never declared
is still followed, and a declared one with no telemetry is reported as missing.
"""

from __future__ import annotations

from collections.abc import Iterable

TESTBED_EDGES: tuple[tuple[str, str], ...] = (
    ("gateway", "product-catalog-service"),
    ("gateway", "checkout-service"),
    ("checkout-service", "payment-service"),
)

#: An investigation never walks further than this, however large the graph.
MAX_DEPTH = 3
MAX_SERVICES = 8

Edge = tuple[str, str]


def merge_edges(declared: Iterable[Edge], observed: Iterable[Edge]) -> tuple[Edge, ...]:
    return tuple(dict.fromkeys([*declared, *observed]))


def dependencies_of(service: str, edges: Iterable[Edge]) -> list[str]:
    return [callee for caller, callee in edges if caller == service]


def callers_of(service: str, edges: Iterable[Edge]) -> list[str]:
    return [caller for caller, callee in edges if callee == service]


def investigation_scope(service: str, edges: Iterable[Edge]) -> tuple[list[str], list[Edge]]:
    """`(services, edges)` to inspect: the alerting service, what it depends on
    (breadth first, bounded), and its direct callers for upstream symptoms."""
    edges = tuple(edges)
    services = [service]
    wanted: list[Edge] = []
    frontier = [service]
    for _ in range(MAX_DEPTH):
        next_frontier = []
        for caller in frontier:
            for callee in dependencies_of(caller, edges):
                if callee not in services and len(services) >= MAX_SERVICES:
                    continue
                wanted.append((caller, callee))
                if callee not in services:
                    services.append(callee)
                    next_frontier.append(callee)
        frontier = next_frontier
    for caller in callers_of(service, edges):
        if len(services) < MAX_SERVICES or caller in services:
            wanted.append((caller, service))
            if caller not in services:
                services.append(caller)
    return services, list(dict.fromkeys(wanted))


def call_path(start: str, goal: str, edges: Iterable[Edge]) -> list[Edge] | None:
    """The shortest chain of calls from `start` down to `goal`, or `None`."""
    edges = tuple(edges)
    queue: list[tuple[str, list[Edge]]] = [(start, [])]
    seen = {start}
    while queue:
        service, path = queue.pop(0)
        if service == goal:
            return path
        for callee in dependencies_of(service, edges):
            if callee not in seen and len(path) < MAX_DEPTH:
                seen.add(callee)
                queue.append((callee, [*path, (service, callee)]))
    return None
