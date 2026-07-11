/**
 * M10.3: TypeScript mirrors of the showcase comparison/evaluation artifacts
 * bundled under `frontend/public/showcase/comparisons/` and
 * `frontend/public/showcase/semantic-grounding/` (synced verbatim by
 * `scripts/sync-showcase-assets.mjs` from `showcase/comparisons/*.json` and
 * `showcase/semantic-grounding/*.json`, the latter themselves byte-identical
 * copies of `backend/evaluations/semantic_grounding/runs/.../summary.json`
 * and `.../report.json`). Field names are copied verbatim from those JSON
 * files so the two can be diffed by eye -- these types describe real,
 * already-accepted artifacts, not a new evaluation contract.
 */

export interface MultiScenarioComparisonEntry {
  incident_id: string;
  fault_class: string;
  scenario_id: string;
  root_cause_component: string;
  symptom_component: string;
  failure_mechanism: string;
  grounding_result: boolean;
  v3_overall_result: boolean;
  production_model: string;
  replay_path: string;
  evidence_coverage: {
    context_retrieved_events: number;
    tool_result_events: number;
    total_timeline_events: number;
  };
}

export interface MultiScenarioComparison {
  contract_version: string;
  schema_version: string;
  demo_safe: boolean;
  entries: MultiScenarioComparisonEntry[];
  narrative: string;
}

export interface EngineeringEvolutionEntry {
  incident_id: string;
  causal_contract_version: string;
  tool_query_contract_status: string;
  connection_failure_evidence_returned: boolean | null;
  root_cause_component_correct: boolean;
  failure_mechanism_correct: boolean;
  overall_pass: boolean;
}

export interface EngineeringEvolutionComparison {
  contract_version: string;
  schema_version: string;
  demo_safe: boolean;
  entries: EngineeringEvolutionEntry[];
  narrative: string;
}

/** Mirrors the `model_comparison_summary` object embedded in each incident's
 * `replay.json` (already bundled per-incident, no separate sync needed). */
export interface ModelComparisonRow {
  model_id: string;
  provider: string;
  requested_role: string;
  availability_status?: string;
  status: string;
  skip_reason?: string | null;
  all_dimensions_correct: boolean | null;
  root_cause_component?: string | null;
  failure_mechanism?: string | null;
  causal_consequence?: string | null;
  dependency_or_resource?: string | null;
  symptom_component?: string | null;
  evidence_ids_used?: string[];
  evidence_reference_valid?: boolean;
  invalid_evidence_ids?: string[];
  latency_ms: number | null;
}

export interface ModelComparisonSummary {
  contract_version: string;
  shadow_label: string;
  rows: ModelComparisonRow[];
}

/** One row of `eval-summary.json`'s `confusion_matrix` -- how many cases
 * whose expected verdict was `expected` were actually judged `actual`. */
export interface SemanticGroundingConfusionMatrixEntry {
  actual: string;
  count: number;
  expected: string;
}

/** Mirrors `showcase/semantic-grounding/eval-summary.json` (the frozen
 * 19-case `ARGUS_SEMANTIC_GROUNDING_EVAL_SET_V1` result). */
export interface SemanticGroundingEvalSummary {
  case_count: number;
  confusion_matrix: SemanticGroundingConfusionMatrixEntry[];
  overall_accuracy: number;
  false_support_count: number;
  false_support_rate: number;
  false_rejection_count: number;
  false_rejection_rate: number;
  contradiction_detection_accuracy: number;
  contradiction_assessable_count: number;
  deterministic_guard_coverage: number;
  semantic_judge_invocation_rate: number;
  judge_model_id: string;
  contract_version: string;
}

/** Mirrors `showcase/semantic-grounding/real-inc-005-falsification.json`. */
export interface RealInc005FalsificationAssertion {
  assertion_field: string;
  assertion_value: string;
  cited_support_evidence_ids: string[];
  contradicting_evidence_ids: string[];
  reason_codes: string[];
  semantic_support_status: string;
  structural_validity: boolean;
  supported_evidence_ids: string[];
  unsupported_evidence_ids: string[];
  validator_provenance: string;
}

export interface RealInc005Falsification {
  contract_version: string;
  claim_under_test: string;
  falsification_result: string;
  generated_at_utc: string;
  all_assertions: RealInc005FalsificationAssertion[];
  failure_mechanism: {
    asserted_value: string;
    cited_supports_evidence_ids: string[];
    v2_grounding_result: string;
    v3_reason_codes: string[];
    v3_semantic_support_status: string;
    v3_validator_provenance: string;
  };
}

/** M10.5: `showcase/semantic-grounding/real-inc-001-falsification.json` --
 * byte-identical contract shape to `RealInc005Falsification` (both are
 * `ARGUS_M9_7_REAL_INC_00{1,5}_FALSIFICATION_V1`, same fields), just a
 * different incident's falsification report. Kept as a distinct alias
 * (rather than reusing the name `RealInc005Falsification` for both) so call
 * sites read honestly about which incident's report they hold. */
export type RealInc001Falsification = RealInc005Falsification;
