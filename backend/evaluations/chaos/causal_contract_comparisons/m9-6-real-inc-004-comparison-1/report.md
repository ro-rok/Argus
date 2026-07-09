# ARGUS M9.6 V2 vs V3 Causal Contract Comparison -- REAL-INC-004 (chaos-002)

- v2_overall_pass: False
- v3_overall_pass: False
- causal_contract_scored: ARGUS_STRUCTURED_CAUSAL_V3
- component_scoring_field: root_cause_component

## V2 dimension scores
{
  "affected_component_correct": false,
  "failure_mechanism_correct": false,
  "dependency_or_resource_correct": true,
  "causal_consequence_correct": true,
  "grounding_valid": true,
  "evidence_ids_valid": true,
  "real_provider_evidence_present": true,
  "alert_contamination_absent": true,
  "chaos_restored": true,
  "testbed_recovered": true
}

## V3 dimension scores
{
  "symptom_component_correct": true,
  "root_cause_component_correct": true,
  "failure_mechanism_correct": false,
  "dependency_or_resource_correct": true,
  "causal_consequence_correct": true
}

## Notes
