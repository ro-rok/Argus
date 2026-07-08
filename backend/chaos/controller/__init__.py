"""ARGUS M8.4 deterministic chaos controller.

Drives real, bounded, automatically-reversible fault injection against the
M8.2 Docker Compose testbed, using the frozen M8.1 `ChaosScenario` contract
(`chaos.schemas`/`chaos.registry`) as the sole source of scenario
definitions and the real M8.3 observability providers
(`app.providers.observability`) for signal detection.

This package never imports `app.agent.*` or `app.api.*` -- it never invokes
the production ARGUS agent, never calls the alert-ingestion endpoint, and
never runs the ARQ worker (see backend/tests/test_chaos_controller_isolation.py). It is
controller/evaluator-owned: ground-truth causal dimensions and injection
internals may appear in its own execution artifacts, but never in anything
agent-visible.
"""
