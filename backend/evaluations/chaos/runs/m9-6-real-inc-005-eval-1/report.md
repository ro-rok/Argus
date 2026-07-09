# ARGUS M8.6 Chaos Real-Incident Evaluation Report

- **Evaluation run ID:** m9-6-real-inc-005-eval-1
- **Timestamp:** 2026-07-09T11:39:19.153539+00:00
- **Record count:** 1
- **Live-accepted count:** 1
- **Blocked / not-live-validated count:** 0
- **Overall real-incident pass count:** 0

This report is produced by the general, reusable M8.6 chaos evaluator (`backend/evaluations/chaos/`) -- separate from the frozen M7 `ARGUS_E2E_BASELINE_V1` / `ARGUS_E2E_CAUSAL_COMPARISON_V1` benchmark and from M8.5's narrow, pre-registered `chaos.real_incident.chaos_match` chaos-001-only comparison. Neither is modified by this evaluator, and no source artifact under `backend/chaos/artifacts/...` is mutated by generating this report.

## chaos-003 -- run-20260709T113208Z-c260e439

- **Live validation status:** live_accepted
- **Infrastructure:** PASSED
- **Evidence pipeline / real telemetry path:** PASSED
- **Causal diagnosis:** DID NOT PASS
- **Overall real-incident pass:** False

**Dimension scores:**
  - `affected_component_correct`: True
  - `failure_mechanism_correct`: False
  - `dependency_or_resource_correct`: False
  - `causal_consequence_correct`: False
  - `grounding_valid`: True
  - `evidence_ids_valid`: True
  - `real_provider_evidence_present`: True
  - `alert_contamination_absent`: True
  - `chaos_restored`: True
  - `testbed_recovered`: True

**Failure taxonomy:** real_provider_evidence_passed, grounding_passed, affected_component_match, failure_mechanism_miss, dependency_miss, consequence_miss

