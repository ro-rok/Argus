# ARGUS M8.6 Chaos Real-Incident Evaluation Report

- **Evaluation run ID:** m9-6-real-inc-004-eval-1
- **Timestamp:** 2026-07-09T11:31:02.214821+00:00
- **Record count:** 1
- **Live-accepted count:** 1
- **Blocked / not-live-validated count:** 0
- **Overall real-incident pass count:** 0

This report is produced by the general, reusable M8.6 chaos evaluator (`backend/evaluations/chaos/`) -- separate from the frozen M7 `ARGUS_E2E_BASELINE_V1` / `ARGUS_E2E_CAUSAL_COMPARISON_V1` benchmark and from M8.5's narrow, pre-registered `chaos.real_incident.chaos_match` chaos-001-only comparison. Neither is modified by this evaluator, and no source artifact under `backend/chaos/artifacts/...` is mutated by generating this report.

## chaos-002 -- run-20260709T112408Z-3cb339e7

- **Live validation status:** live_accepted
- **Infrastructure:** PASSED
- **Evidence pipeline / real telemetry path:** PASSED
- **Causal diagnosis:** DID NOT PASS
- **Overall real-incident pass:** False

**Dimension scores:**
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

**Failure taxonomy:** real_provider_evidence_passed, grounding_passed, affected_component_miss, failure_mechanism_miss, dependency_match, consequence_match

