/**
 * M10.5 (ARGUS Lab, Models tab): model-behavior-on-identical-evidence
 * presentation model. Role labeling reuses `roleLabel()` from
 * `lib/homepage/model-comparison.ts` (M10.3) rather than re-deriving a
 * second role->label map -- GPT-5.5's real `requested_role` ("frontier")
 * always resolves to "Shadow / semantic judge", never "live investigator".
 *
 * Deliberately NOT a leaderboard: this never computes a composite/ranked
 * score across models. Each incident's rows are shown side by side with
 * their own per-dimension detail so a reviewer can see where models agree
 * and disagree on the *same* bounded evidence, not who "won".
 */

import { roleLabel } from "@/lib/homepage/model-comparison";
import type { ModelComparisonRow } from "@/lib/investigation/comparison-types";
import type { M96ShadowComparisonByIncident, M96ShadowComparisonRow, ModelValidationSummary } from "@/lib/investigation/lab-types";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";

export interface ModelRoleSummaryRow {
  modelId: string;
  provider: string;
  requestedRole: string;
  roleLabel: string;
  casesTotal: number;
  casesAvailable: number;
  casesSkipped: number;
  evidenceReferenceValidRate: number | null;
  meanLatencyMs: number | null;
  allDimensionsCorrectRate: number | null;
}

export interface PerIncidentModelRow {
  modelId: string;
  provider: string;
  requestedRole: string;
  roleLabel: string;
  status: string;
  skipReason: string | null;
  allDimensionsCorrect: boolean | null;
  dimensionScores: M96ShadowComparisonRow["dimension_scores"] | null;
  rootCauseComponent: string | null;
  failureMechanism: string | null;
  causalConsequence: string | null;
  dependencyOrResource: string | null;
  symptomComponent: string | null;
  evidenceIdsUsed: string[] | null;
  evidenceReferenceValid: boolean | null;
  invalidEvidenceIds: string[];
  latencyMs: number | null;
}

export interface PerIncidentModelComparison {
  incidentId: string;
  sourceLabel: string;
  contractVersion: string;
  rows: PerIncidentModelRow[];
}

export interface ModelsLabView {
  m93RoleSummary: { shadowLabel: string; totalCasesPerModel: number; roles: ModelRoleSummaryRow[] };
  m96ShadowRoleSummary: Maybe<{ note: string; shadowLabel: string; totalCasesPerModel: number; roles: ModelRoleSummaryRow[] }>;
  perIncident: PerIncidentModelComparison[];
}

function toRoleSummaryRow(summary: ModelValidationSummary["role_summaries"][number]): ModelRoleSummaryRow {
  return {
    modelId: summary.model_id,
    provider: summary.provider,
    requestedRole: summary.requested_role,
    roleLabel: roleLabel(summary.requested_role),
    casesTotal: summary.cases_total,
    casesAvailable: summary.cases_available,
    casesSkipped: summary.cases_skipped,
    evidenceReferenceValidRate: summary.evidence_reference_valid_rate,
    meanLatencyMs: summary.mean_latency_ms,
    allDimensionsCorrectRate: summary.suite_a_all_dimensions_correct_rate ?? summary.all_dimensions_correct_rate ?? null,
  };
}

function fromModelComparisonRow(row: ModelComparisonRow): PerIncidentModelRow {
  return {
    modelId: row.model_id,
    provider: row.provider,
    requestedRole: row.requested_role,
    roleLabel: roleLabel(row.requested_role),
    status: row.status,
    skipReason: row.skip_reason ?? null,
    allDimensionsCorrect: row.all_dimensions_correct,
    dimensionScores: null,
    rootCauseComponent: row.root_cause_component ?? null,
    failureMechanism: row.failure_mechanism ?? null,
    causalConsequence: row.causal_consequence ?? null,
    dependencyOrResource: row.dependency_or_resource ?? null,
    symptomComponent: row.symptom_component ?? null,
    evidenceIdsUsed: row.evidence_ids_used ?? null,
    evidenceReferenceValid: row.evidence_reference_valid ?? null,
    invalidEvidenceIds: row.invalid_evidence_ids ?? [],
    latencyMs: row.latency_ms,
  };
}

function fromM96ShadowRow(row: M96ShadowComparisonRow): PerIncidentModelRow {
  return {
    modelId: row.model_id,
    provider: row.provider,
    requestedRole: row.requested_role,
    roleLabel: roleLabel(row.requested_role),
    status: row.status,
    skipReason: row.skip_reason,
    allDimensionsCorrect: row.all_dimensions_correct,
    dimensionScores: row.dimension_scores,
    rootCauseComponent: row.root_cause_component,
    failureMechanism: row.failure_mechanism,
    causalConsequence: row.causal_consequence,
    dependencyOrResource: row.dependency_or_resource,
    symptomComponent: row.symptom_component,
    evidenceIdsUsed: row.evidence_ids_used,
    evidenceReferenceValid: row.evidence_reference_valid,
    invalidEvidenceIds: row.invalid_evidence_ids,
    latencyMs: row.latency_ms,
  };
}

/** REAL-INC-003's model-comparison rows come from the replay-embedded
 * `model_comparison_summary` (the same M9.3 data `buildModelComparisonPreview`
 * reads on the homepage) -- passed in already-extracted so this module never
 * re-parses `ReplayTranscript` itself. */
export function buildModelsLabView(
  m93Summary: ModelValidationSummary,
  m96ShadowSummary: ModelValidationSummary | null,
  realInc003Rows: ModelComparisonRow[] | null,
  m96ShadowComparison: M96ShadowComparisonByIncident | null,
): Maybe<ModelsLabView> {
  if (!m93Summary.role_summaries || m93Summary.role_summaries.length === 0) {
    return unavailable("The M9.3 model-validation role summary has no role rows -- refusing to render an empty Models tab.");
  }

  const perIncident: PerIncidentModelComparison[] = [];

  if (realInc003Rows && realInc003Rows.length > 0) {
    perIncident.push({
      incidentId: "REAL-INC-003",
      sourceLabel: "M9.3 model-validation shadow comparison (embedded in replay.json)",
      contractVersion: "ARGUS_MODEL_COMPARISON_BY_INCIDENT_V1",
      rows: realInc003Rows.filter((row) => row.status !== "skipped").map(fromModelComparisonRow),
    });
  }

  if (m96ShadowComparison) {
    for (const incidentId of ["REAL-INC-004", "REAL-INC-005"]) {
      const rows = m96ShadowComparison.comparisons[incidentId];
      if (!rows || rows.length === 0) continue;
      perIncident.push({
        incidentId,
        sourceLabel: m96ShadowComparison.shadow_label,
        contractVersion: m96ShadowComparison.contract_version,
        rows: rows.filter((row) => row.status !== "skipped").map(fromM96ShadowRow),
      });
    }
  }

  return available({
    m93RoleSummary: {
      shadowLabel: m93Summary.shadow_label,
      totalCasesPerModel: m93Summary.total_cases_per_model,
      roles: m93Summary.role_summaries.map(toRoleSummaryRow),
    },
    m96ShadowRoleSummary: m96ShadowSummary
      ? available({
          note: m96ShadowSummary.note ?? "Additive M9.6 shadow round -- does not supersede the M9.3 baseline.",
          shadowLabel: m96ShadowSummary.shadow_label,
          totalCasesPerModel: m96ShadowSummary.total_cases_per_model,
          roles: m96ShadowSummary.role_summaries.map(toRoleSummaryRow),
        })
      : unavailable("The M9.6 shadow model-validation summary was not available."),
    perIncident,
  });
}
