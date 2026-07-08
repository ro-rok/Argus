"""M8.6: the general, reusable chaos real-incident evaluator.

Scores an ARGUS structured causal hypothesis (as already produced and
persisted by a real M8.5-style run) against an M8.1 `ChaosScenario`'s frozen
`ground_truth_causal_dimensions`, across scenarios, using deterministic rules
only -- no LLM judge anywhere in this package.

This package is a leaf, exactly like `backend/chaos/real_incident/` and the
rest of `backend/evaluations/`: it reads `chaos.schemas`, `chaos.registry`,
`chaos.controller.execution_record`, and `chaos.real_incident.*`
one-directionally (never imported back by `chaos/` or `app/` -- covered by
`test_production_app_package_never_imports_the_evaluations_package` and
`test_production_app_package_never_imports_the_chaos_package`, plus this
package's own `test_chaos_evaluator_isolation.py`). It imports **nothing**
from `backend/app/` at all -- every field it needs (provider-source summary,
evidence-ID validation summary, grounding result, the structured causal
hypothesis as a plain dict) is already computed and persisted on the M8.5
`RealIncidentRunArtifact` by `chaos.real_incident`'s own modules, so this
evaluator only ever re-reads already-validated summaries, never re-derives
grounding or evidence-ID semantics itself.

Explicitly separate from:
  - `backend/evaluations/schemas.py` / `causal_adapter*.py` -- the frozen M7
    end-to-end benchmark (`ARGUS_E2E_BASELINE_V1`,
    `ARGUS_E2E_CAUSAL_COMPARISON_V1`) and its adapters. Nothing in this
    package reads, writes, or scores against that manifest/label space.
  - `backend/chaos/real_incident/chaos_match.py` -- M8.5's narrow,
    chaos-001-only, pre-registered keyword comparison, kept exactly as-is.
    This package defines its own evaluator-owned scoring rules
    (`evaluations.chaos.rules`) rather than importing or modifying it.

Never mutates any existing artifact under `backend/chaos/artifacts/...` --
this package only ever reads those files and writes its own output under
`backend/evaluations/chaos/runs/<evaluation_run_id>/`.
"""
