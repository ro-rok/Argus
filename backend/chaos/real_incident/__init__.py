"""M8.5: the first real live-incident acceptance run through the actual
ARGUS agent, against a real M8.4 chaos fault.

This package is a leaf, exactly like `backend/evaluations/` -- it reads
`app.agent.investigation.{evidence_identity,causal_grounding}` and
`chaos.schemas` one-directionally (never imported back by `app/`, per the
existing `test_production_app_package_never_imports_the_chaos_package`
boundary test). It never imports `app.agent.investigation.graph`,
`app.agent.investigation.nodes`, `app.services.investigation`, or
`app.worker` -- the M8.5 runner is required to drive one real, separate
ARGUS API process and one real, separate ARQ worker process over the real
HTTP API, never an in-process graph call (see
backend/tests/test_real_incident_isolation.py).

Nothing here changes graph topology, prompts, confidence weights, retrieval
ranking, grounding semantics, or evidence-ID semantics -- this package only
reads and validates already-produced incident state.
"""
