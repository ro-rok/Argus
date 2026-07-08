# ARGUS M8.6 Chaos Real-Incident Evaluation Report

- **Evaluation run ID:** m8-6-chaos-001-report-1
- **Timestamp:** 2026-07-08T11:25:47.800251+00:00
- **Record count:** 1
- **Live-accepted count:** 1
- **Blocked / not-live-validated count:** 0
- **Overall real-incident pass count:** 0

This report is produced by the general, reusable M8.6 chaos evaluator (`backend/evaluations/chaos/`) -- separate from the frozen M7 `ARGUS_E2E_BASELINE_V1` / `ARGUS_E2E_CAUSAL_COMPARISON_V1` benchmark and from M8.5's narrow, pre-registered `chaos.real_incident.chaos_match` chaos-001-only comparison. Neither is modified by this evaluator, and no source artifact under `backend/chaos/artifacts/...` is mutated by generating this report.

## chaos-001 -- run-20260708T095425Z-21c390ec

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

**Failure taxonomy:** chaos_recovery_poll_timeout, real_provider_evidence_passed, grounding_passed, affected_component_miss, failure_mechanism_miss, dependency_match, consequence_match

**Notes:**
  - The chaos ExecutionRecord reported final_status=failed solely because its own post-restore sustained-recovery polling window timed out; restoration and the independent post-run preflight both succeeded, so this is classified as a benign polling-window edge case, not a real chaos-execution failure.
  - The agent named the symptom service (checkout-service) as the affected component instead of the actual failed dependency (payment-service).
  - The agent described the failure mechanism as a timeout rather than chaos-001's actual mechanism: immediate payment-service unavailability (connection-refused/reset from a killed process, not a slow response).

## M8.5 chaos-001 finding summary

- M8.5 infrastructure passed.
- M8.5 real telemetry path passed.
- M8.5 diagnosis did not pass.
- The agent confused the symptom service with the failed dependency/component (named checkout-service as the affected component instead of payment-service).
- The agent described a timeout rather than chaos-001's actual mechanism: immediate payment-service unavailability (connection-refused/reset from a killed process).
- This should guide future agent improvements; no prompt tuning was performed in M8.6.

