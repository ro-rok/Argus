# ARGUS M8.9 Causal Contract V2/V3 Comparison Report

- **Evaluation run ID:** m8-9-real-inc-002-comparison-1
- **Incident:** REAL-INC-002 / scenario chaos-001
- **Real incident run artifact:** run-20260708T170507Z-4826ef46
- **Chaos execution:** chaos-001-20260708T170620Z-f2004139

This report scores the SAME real-incident run under both the frozen M8.6 V2 evaluator (`evaluations.chaos.scorer`, unmodified) and the additive M8.9 V3 evaluator (`evaluations.chaos.scorer_v3`), side by side. Neither evaluator's frozen M8.6 output for any prior run is retroactively changed by generating this report.

**Methodology note:** M8.8 added a real per-node LLM-call-count increase in `hypothesis_generator_node` -- every investigation now makes an additional structured-output call for the V3 hypothesis, alongside (never instead of) the existing V2 call. Both are generated from materially the same incident state/evidence, but they are separate structured-output calls and therefore independent model samples. This comparison is a **paired same-state, independent-generation comparison** -- not a controlled same-generation field ablation.

## Shared dimensions (hypothesis-version-agnostic)

- **Infrastructure:** PASSED
- **Evidence pipeline / real telemetry path:** PASSED
- **Alert contamination absent:** PASSED
- **Evidence-ID validity:** True (8/8 valid)
- **Real provider evidence (not mock):** True

## V2 (`affected_component`)

  - `affected_component_correct`: False
  - `failure_mechanism_correct`: False
  - `dependency_or_resource_correct`: True
  - `causal_consequence_correct`: True
  - `grounding_valid`: True
  - `evidence_ids_valid`: True
  - `real_provider_evidence_present`: True
  - `alert_contamination_absent`: True
  - `chaos_restored`: True
  - `testbed_recovered`: True
- **V2 grounding valid:** PASSED
- **V2 causal diagnosis valid:** DID NOT PASS
- **V2 overall pass:** False

## V3 (`symptom_component` / `root_cause_component`)

- **V3 available (status == 'ok'):** True
- **symptom_component observed:** 'checkout-service'
- **root_cause_component observed:** 'payment-service'
  - `symptom_component_correct`: True
  - `root_cause_component_correct`: True
  - `failure_mechanism_correct`: False
  - `dependency_or_resource_correct`: True
  - `causal_consequence_correct`: False
- **V3 grounding valid:** PASSED
- **V3 causal diagnosis valid:** DID NOT PASS
- **V3 overall pass:** False

## Selection rule (single `primary` verdict, if one caller wants only one)

- **causal_contract_scored:** ARGUS_STRUCTURED_CAUSAL_V3
- **component_scoring_field:** root_cause_component

**V3 failure taxonomy:** symptom_component_match, root_cause_component_match, failure_mechanism_miss, dependency_match, consequence_miss, grounding_passed

**Notes:**
  - The chaos ExecutionRecord reported final_status=failed solely because its own post-restore sustained-recovery polling window timed out; restoration and the independent post-run preflight both succeeded, so this is classified as a benign polling-window edge case, not a real chaos-execution failure.
  - The agent named the symptom service (checkout-service) as the affected component instead of the actual failed dependency (payment-service).
  - The agent described the failure mechanism as a timeout rather than chaos-001's actual mechanism: immediate payment-service unavailability (connection-refused/reset from a killed process, not a slow response).

