/**
 * M10.5 (ARGUS Lab): TypeScript mirrors of the model-validation, embedding-
 * validation, retrieval, and limitations artifacts newly bundled under
 * `frontend/public/showcase/model-validation/`, `.../retrieval/`, and
 * `.../limitations.json` (synced verbatim by `scripts/sync-showcase-assets.mjs`
 * from `showcase/model-validation/*.json`, `showcase/retrieval/*.json`, and
 * `showcase/limitations.json` -- themselves byte-identical copies of
 * `backend/evaluations/model_validation/*.json`). Field names are copied
 * verbatim so these can be diffed by eye against the real artifacts -- none
 * of this is a new evaluation contract.
 */

/** Mirrors `model-validation/summary.json` (M9.3, 8 cases/model) and
 * `model-validation/m9_6_shadow_summary.json` (M9.6, additive REAL-INC-004/005
 * shadow round) -- same `ARGUS_MODEL_VALIDATION_SUMMARY_V1` contract, just a
 * different case count/incident scope. `all_dimensions_correct_rate` only
 * exists on the M9.6 shape; M9.3's `summary.json` instead reports
 * `suite_a_all_dimensions_correct_rate` -- both are read defensively as
 * optional so one type serves both files without conflating them. */
export interface ModelValidationRoleSummary {
  model_id: string;
  model_family: string;
  provider: string;
  requested_role: string;
  cases_total: number;
  cases_available: number;
  cases_error: number;
  cases_skipped: number;
  evidence_reference_valid_rate: number | null;
  mean_latency_ms: number | null;
  mean_field_completeness?: number | null;
  suite_a_all_dimensions_correct_rate?: number | null;
  all_dimensions_correct_rate?: number | null;
}

export interface ModelValidationSummary {
  contract_version: string;
  role_summaries: ModelValidationRoleSummary[];
  shadow_label: string;
  total_cases_per_model: number;
  note?: string;
}

/** Mirrors `model-validation/embedding_summary.json`. `hybrid_rrf_reference`
 * has no `mrr` field in the real artifact -- callers must render that as
 * unavailable, never compute or estimate one. */
export interface EmbeddingReferenceMethod {
  method: string;
  mean_hit_at_3: number;
  mean_recall_at_3: number;
  latency_ms: number;
  mrr?: number;
}

export interface EmbeddingModelSummary {
  model_id: string;
  requested_role: string;
  availability_status: string;
  mean_hit_at_3: number;
  mean_recall_at_3: number;
  mrr: number;
  estimated_cost_usd: number;
  latency_ms: number;
}

export interface EmbeddingValidationSummary {
  contract_version: string;
  showcase_label: string;
  example_semantic_failure_case_query: string;
  hybrid_rrf_reference: EmbeddingReferenceMethod;
  lexical_only_reference: EmbeddingReferenceMethod;
  model_summaries: EmbeddingModelSummary[];
  why_hybrid_retention_recommended: string;
}

/** Mirrors `comparisons/model_comparison_by_incident_m9_6.json` (per-model,
 * per-incident dimension-level scoring for REAL-INC-004/005 -- distinct from
 * the coarser `ModelComparisonRow` embedded in each incident's `replay.json`,
 * because this shape carries a nested `dimension_scores` breakdown the
 * embedded row does not.) */
export interface M96ShadowDimensionScores {
  symptom_component_correct: boolean;
  root_cause_component_correct: boolean;
  dependency_or_resource_correct: boolean;
  failure_mechanism_correct: boolean;
  causal_consequence_correct: boolean;
}

export interface M96ShadowComparisonRow {
  model_id: string;
  provider: string;
  requested_role: string;
  availability_status: string;
  status: string;
  skip_reason: string | null;
  all_dimensions_correct: boolean | null;
  dimension_scores: M96ShadowDimensionScores | null;
  root_cause_component: string | null;
  symptom_component: string | null;
  failure_mechanism: string | null;
  causal_consequence: string | null;
  dependency_or_resource: string | null;
  evidence_ids_used: string[] | null;
  evidence_reference_valid: boolean;
  invalid_evidence_ids: string[];
  latency_ms: number | null;
}

export interface M96ShadowComparisonByIncident {
  contract_version: string;
  shadow_label: string;
  comparisons: Record<string, M96ShadowComparisonRow[]>;
}

/** Mirrors `limitations.json` (`ARGUS_LIMITATIONS_V1`). */
export interface LimitationEntry {
  id: number;
  slug: string;
  title: string;
  limitation: string;
  evidence: string;
  current_mitigation: string;
  future_engineering_path: string;
  why_accepted: string;
  relevant_artifacts: string[];
}

export interface LimitationsDocument {
  contract_version: string;
  limitation_count: number;
  limitations: LimitationEntry[];
}

/** Mirrors `retrieval/retrieval_examples.json`
 * (`ARGUS_PHASE_B_RETRIEVAL_EVIDENCE_V1`) -- an exploratory, qualitative RRF
 * ranking spot-check over 8 queries, NOT the aggregate Hit@k/Recall@k/MRR
 * embedding-model comparison (that lives in `EmbeddingValidationSummary`
 * above). The two must never be conflated into one "retrieval benchmark". */
export interface PhaseBTopKEntry {
  doc_id: string;
  position: number;
  section: string;
  service: string;
  source_type: string;
  is_phase_b: boolean;
  fused_score: number;
  vector_rank: number;
  lexical_rank: number;
}

export interface PhaseBQuery {
  query: string;
  notes: string;
  status: string;
  assessment: string;
  top_k: PhaseBTopKEntry[];
}

export interface PhaseBRetrievalEvidence {
  contract_version: string;
  corpus_summary: {
    total_candidate_documents: number;
    phase_b_eligible_documents: number;
  };
  queries: PhaseBQuery[];
}

/** Mirrors `showcase/incidents/{id}/forensic.json`
 * (`ARGUS_SHOWCASE_FORENSIC_PACKAGE_V1`) -- a bounded, already-accepted
 * forensic-inference package. `findings` is intentionally typed as a loosely
 * bounded record (its shape varies per incident's own forensic script
 * output) rather than a fixed schema, since no shared Pydantic contract
 * unifies it across REAL-INC-001..005 the way the replay/evidence contracts
 * do -- every read site must still fail closed on missing fields rather than
 * assume a shape. */
export interface ForensicPackage {
  contract_version: string;
  demo_safe: boolean;
  schema_version: string;
  forensic_run_id: string;
  incident_id: string;
  source_path: string;
  source_sha256: string;
  findings: Record<string, unknown>;
}
