/**
 * M10.2: TypeScript mirror of `ARGUS_INVESTIGATION_REPLAY_V1`
 * (`backend/evaluations/replay/contract.py`) and the surrounding
 * `ARGUS_SHOWCASE_PACKAGE_V1` schemas (`backend/evaluations/showcase/
 * package_schemas.py`). These are the ALREADY-BUILT, hash-verified, static
 * demo transcripts for REAL-INC-001..005 -- a genuinely different backend
 * truth from the live `ARGUS_INVESTIGATION_EVENT_V1` stream (see
 * `docs/progress-notes.md`'s M10.2 entry for the full architecture
 * decision), bundled into `frontend/public/showcase/` by
 * `scripts/sync-showcase-assets.mjs`. Field names/enums are copied
 * verbatim from the Pydantic source so the two can be diffed by eye.
 */

export const REPLAY_CONTRACT_VERSION = "ARGUS_INVESTIGATION_REPLAY_V1" as const;

export const PROVENANCE_CLASSES = [
  "runtime_observed",
  "artifact_derived",
  "forensic_inference",
  "evaluator_result",
  "showcase_annotation",
  "historical_unavailable",
] as const;
export type ProvenanceClass = (typeof PROVENANCE_CLASSES)[number];

/** Only these two classes may ever be presented as "what the agent
 * actually did during the original investigation" -- mirrors
 * `RENDERABLE_AS_ORIGINAL_INVESTIGATION` in `contract.py`. */
export const RENDERABLE_AS_ORIGINAL_INVESTIGATION: ReadonlySet<ProvenanceClass> = new Set([
  "runtime_observed",
  "artifact_derived",
]);

export type PresentationRole = "agent_said" | "system_observed" | "forensics_concluded";

export type ReplayPhase =
  | "alert_received"
  | "triage"
  | "context_retrieved"
  | "investigation_planned"
  | "tool_call"
  | "tool_result"
  | "tool_query_contract_rejected"
  | "evidence_gap"
  | "hypothesis"
  | "evidence_validation"
  | "confidence"
  | "causal_hypothesis_v2"
  | "causal_hypothesis_v3"
  | "action_decision"
  | "approval_or_escalation"
  | "recovery"
  | "postmortem"
  | "forensic_result";

export interface ReplayEvent {
  event_id: string;
  sequence_index: number;
  timestamp_relative_ms: number | null;
  phase: ReplayPhase;
  title: string;
  summary: string;
  detail: string | null;
  actor: string;
  status: string;
  provenance_class: ProvenanceClass;
  presentation_role: PresentationRole | null;
  source_node: string | null;
  tool_name: string | null;
  tool_args_scrubbed: Record<string, unknown> | null;
  tool_result_summary: string | null;
  evidence_ids: string[];
  retrieved_doc_ids: string[];
  causal_fields: Record<string, { value: unknown; evidence_ids: string[]; uncertainty: number | null }> | null;
  confidence_snapshot: Record<string, unknown> | null;
  grounding_status: string | null;
  contract_events: Record<string, unknown> | null;
  comparison_annotations: Record<string, unknown> | null;
  display_hints: Record<string, unknown> | null;
  forensic_source: string | null;
  evaluator_contract: string | null;
  historical_unavailable_reason: string | null;
}

export interface EvaluationSummary {
  contract_version: string;
  overall_real_incident_pass: boolean | null;
  dimension_matches: Record<string, unknown>;
  grounding_valid: boolean | null;
  notes: string[];
}

export interface ForensicSummary {
  forensic_run_id: string;
  forensic_source_paths: string[];
  likely_failure_mode: string | null;
  residual_failure_classification: string[];
  recommendation: string | null;
  key_answers: Record<string, unknown>;
}

export interface ReplayTranscript {
  contract_version: typeof REPLAY_CONTRACT_VERSION;
  replay_id: string;
  incident_id: string;
  scenario_id: string;
  title: string;
  subtitle: string;
  narrative_summary: string;
  source_artifacts: string[];
  source_hashes: Record<string, string>;
  generated_at: string | null;
  demo_safe: boolean;
  historical_limitations: string[];
  services: string[];
  timeline_events: ReplayEvent[];
  final_state: Record<string, unknown>;
  evaluation_summary: EvaluationSummary;
  forensic_summary: ForensicSummary;
  model_comparison_summary: Record<string, unknown> | null;
  known_limitations: string[];
  tags: string[];
}

/** Mirrors `IncidentSummary` (`package_schemas.py`) -- `showcase/incidents/
 * {id}/summary.json`. */
export interface ShowcaseIncidentSummary {
  contract_version: string;
  schema_version: string;
  incident_id: string;
  scenario_id: string;
  title: string;
  subtitle: string;
  final_status: string | null;
  argus_incident_final_status: string | null;
  overall_pass: boolean | null;
  dimension_matches: Record<string, unknown>;
  services: string[];
  tags: string[];
  source_hashes: Record<string, string>;
  demo_safe: boolean;
  known_limitations: string[];
}

/** Mirrors `EvidenceAppendixEntry`/`EvidenceAppendix` -- `showcase/incidents/
 * {id}/evidence.json`. */
export interface ShowcaseEvidenceEntry {
  evidence_id: string;
  kind: "tool_evidence" | "retrieved_context";
  tool_name: string | null;
  tool_args_scrubbed: Record<string, unknown> | null;
  summary: string;
  detail: string | null;
  provenance_class: string;
}

export interface ShowcaseEvidenceAppendix {
  contract_version: string;
  schema_version: string;
  incident_id: string;
  demo_safe: boolean;
  entries: ShowcaseEvidenceEntry[];
}

/** Mirrors `PackageManifest` -- `showcase/manifest.json`. */
export interface ShowcaseManifest {
  contract_version: string;
  schema_version: string;
  demo_safe: boolean;
  incident_ids: string[];
  model_validation_status: "present" | "skipped";
  known_limitations_count: number;
}
