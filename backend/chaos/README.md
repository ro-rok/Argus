# ARGUS Chaos Scenario Contract (M8.1)

## Status

**Built now (M8.1):** a frozen, versioned, offline Pydantic/YAML contract
describing what a real chaos experiment *is* — `backend/chaos/schemas.py`
(the contract), `backend/chaos/registry.py` (the YAML loader/validator), and
three initial scenarios in `backend/chaos/scenarios/`. Nothing here runs
Docker, Prometheus, or any real fault injection.

**Explicitly deferred:**
- **M8.2** — the actual chaos-engineering testbed: Google's "Online Boutique"
  microservices demo via Docker Compose, Prometheus instrumentation, and a
  real chaos controller that reads a `ChaosScenario` and actually kills a
  container / injects latency / applies resource pressure against it.
- **M8.2+** — a chaos evaluator that scores the agent's investigation output
  against a scenario's `ground_truth_causal_dimensions`, analogous to how
  `backend/evaluations/` scores the frozen benchmark manifest.

This mirrors how M7 was sequenced: M7.1 froze the benchmark manifest
contract before M7.2/M7.3 built the metric engine and ran it live. M8.1 does
the same thing for chaos experiments before any real infrastructure exists.

## Contract version

`ARGUS_CHAOS_SCENARIO_V1` (`chaos.schemas.ARGUS_CHAOS_SCENARIO_V1`). Every
`ChaosScenario` must declare exactly this value in its `contract_version`
field — Pydantic rejects any other value or a missing field before any
other validation runs (fail-closed, not a best-effort check).

If the contract shape needs to change later (new required field, changed
vocabulary, etc.), that must be a new `ARGUS_CHAOS_SCENARIO_V2` constant and
a new `Literal`, following the same pattern `backend/evaluations/` uses for
its own versioned contracts (e.g. `ARGUS_CAUSAL_GROUNDING_V1` →
`ARGUS_CAUSAL_GROUNDING_V2`) — never silently reinterpreting `V1` scenarios
under new rules.

## Package layout

| Path | Purpose |
|---|---|
| `schemas.py` | The `ARGUS_CHAOS_SCENARIO_V1` Pydantic contract: `ChaosScenario` and its nested models, plus the agent-visible projection (`AgentVisibleAlert`, `to_agent_visible_alert()`). |
| `registry.py` | Loads and validates every YAML file in `scenarios/`, rejects duplicate `scenario_id` values. No run-tracking, no immutable-artifact staging — this is a contract layer, not a benchmark-run engine. |
| `scenarios/*.yaml` | The frozen scenario definitions themselves (`chaos-001`, `chaos-002`, `chaos-003` — see below). |

`backend/chaos/` has **zero import dependency on `backend/app/` or
`backend/evaluations/`**. It duplicates (does not import) the small
`error_rate`/`latency`/`utilization`/`error_count` metric-semantic
vocabulary from `app/domain/metrics.py`, so this package's contamination
boundary is provable by the simple fact that no import edge from `chaos` to
`app` exists at all — not merely that the *forbidden-direction* edge is
absent.

## Who sees what

| Field / concept | Production agent (`backend/app/`) | Chaos controller (M8.2, not built) | Chaos evaluator (M8.2+, not built) |
|---|---|---|---|
| `scenario_id` | via `AgentVisibleAlert.scenario_id` | full | full |
| `observed_alert_service` | via `AgentVisibleAlert.alerting_service` | full | full |
| `human_alert_description` (per signal) | via `AgentVisibleAlert.human_alert_description` | full | full |
| `target_service` (when it differs from `observed_alert_service`) | **never** | full | full |
| `fault_type` / `injection_spec` (SIGKILL, injected latency, resource-pressure params) | **never** | full — needed to actually run the fault | full |
| `ground_truth_causal_dimensions` (5 causal fields) | **never** | not required | full — needed to score the agent's hypothesis |
| `recovery_spec` | **never** | full — needed to know when to stop the experiment | full |
| `safety_allowlisted_services` | **never** | full — needed to enforce the safety allowlist | full |
| `max_duration_seconds` | **never** | full — needed to bound the experiment | full |

The agent only ever sees an `AgentVisibleAlert`, produced by
`chaos.schemas.to_agent_visible_alert(scenario)`. It carries exactly three
fields: `scenario_id`, `alerting_service` (the *observed* alert service,
never the fault's `target_service`), and `human_alert_description`
(PagerDuty-style prose that never names the fault mechanism). This is the
**only** sanctioned way anything agent-facing may derive data from a
`ChaosScenario` — nothing on the agent-visible path should ever call
`model_dump()` on a full `ChaosScenario` and hand it to the agent.

## Why this prevents ground-truth contamination

If the agent could see `fault_type`, `injection_spec`, or
`ground_truth_causal_dimensions` before or during its investigation, any
measured accuracy would be meaningless — the agent could just read the
answer instead of correlating evidence for it, the same failure mode M7's
benchmark-corpus isolation work (`backend/evaluations/corpus.py`,
`live_retrieval.py`) was built to prevent for the static retrieval corpus.
This package applies the same principle to a *live* chaos experiment instead
of a static document corpus:

1. **Structural exclusion** — `AgentVisibleAlert` is a separate, narrower
   Pydantic model; the excluded fields don't exist on it at all, so there is
   no field to accidentally serialize.
2. **Editorial exclusion** — each scenario's `human_alert_description` is
   authored, per-scenario, in ordinary alert prose that never names the
   fault mechanism (it says "5xx rate above threshold", never "SIGKILL" or
   "injected latency").
3. **Enforced by tests, not just convention** —
   `backend/tests/test_chaos_isolation.py` proves, by AST-parsing every file
   under `backend/app/`, that no production file ever imports the `chaos`
   package (mirroring
   `test_evaluation_contract.py::test_production_app_package_never_imports_the_evaluations_package`),
   a secondary substring/path check that no production file references
   chaos scenario filenames by path, and a set of projection tests that
   assert the serialized `AgentVisibleAlert` for every committed scenario
   contains none of the excluded field names or their concrete values.

## The three initial scenarios

- **`chaos-001`** — payment-service is killed outright (`SIGKILL`); the
  symptom is a **checkout-service** 5xx spike. Tests whether the agent
  correlates a downstream dependency's health rather than assuming the
  alerting service is the faulty one.
- **`chaos-002`** — added latency is injected into payment-service's
  `/charge` responses, past checkout-service's own client timeout; the
  symptom is a **checkout-service** latency/timeout alert, not a
  payment-service alert.
- **`chaos-003`** — bounded, safety-capped CPU pressure (capped at 90%,
  targeted at 85%) applied directly to product-catalog-service; the fault
  site and the alert site are the **same** service. This is the deliberate
  contrast to chaos-001/chaos-002: not every incident has a hidden
  downstream cause.

## Adding a new scenario

1. If a new fault type or service is needed, extend `FaultType` /
   `ServiceSlug` in `schemas.py` (and add a matching injection-spec model to
   the `InjectionSpec` discriminated union for a new fault type).
2. Add a new YAML file under `scenarios/` with a unique, machine-safe
   `scenario_id` and every required field from `ChaosScenario`.
3. Run `backend/tests/test_chaos_schemas.py`,
   `test_chaos_registry.py`, and `test_chaos_isolation.py` — the registry
   test will fail loudly on a duplicate `scenario_id`, and the schema tests
   will fail loudly on any missing/invalid field.

## Non-goals for this milestone

No Docker Compose, no Prometheus, no real fault injection, no provider
adapters, no live services, no changes to `backend/app/agent/investigation/`,
`backend/app/domain/`, `backend/evaluations/`, graph topology, prompts,
confidence rules, or evidence-ID contracts.
