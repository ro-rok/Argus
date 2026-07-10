/**
 * M10.3: model comparison preview. Reads the `model_comparison_summary`
 * object already embedded in each incident's bundled `replay.json` (no
 * separate sync needed) -- these are real M9.3/M9.6 shadow-comparison rows,
 * never a new ranking computed here. GPT-5.5 is always labeled via its real
 * `requested_role` ("frontier" -> "Shadow / semantic judge"), never
 * relabeled as a live investigator.
 */

import type { ReplayTranscript } from "@/lib/investigation/replay-types";
import type { ModelComparisonRow, ModelComparisonSummary } from "@/lib/investigation/comparison-types";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";

export interface ModelComparisonPreviewIncident {
  incidentId: string;
  incidentTitle: string;
  shadowLabel: string;
  rows: ModelComparisonRow[];
}

const ROLE_LABELS: Record<string, string> = {
  production: "Production",
  gpt_oss: "Experimental",
  frontier: "Shadow / semantic judge",
  llama_secondary: "Skipped (same as production)",
};

export function roleLabel(role: string): string {
  return ROLE_LABELS[role] ?? role;
}

function extractComparison(replay: ReplayTranscript): Maybe<ModelComparisonPreviewIncident> {
  const summary = replay.model_comparison_summary as unknown as ModelComparisonSummary | null;
  if (!summary || !Array.isArray(summary.rows) || summary.rows.length === 0) {
    return unavailable(`No model_comparison_summary is present for ${replay.incident_id}.`);
  }
  return available({
    incidentId: replay.incident_id,
    incidentTitle: replay.title,
    shadowLabel: summary.shadow_label,
    rows: summary.rows.filter((row) => row.status !== "skipped"),
  });
}

export function buildModelComparisonPreview(
  replayInc003: ReplayTranscript,
  replayInc005: ReplayTranscript,
): ModelComparisonPreviewIncident[] {
  return [extractComparison(replayInc003), extractComparison(replayInc005)]
    .filter((result): result is { available: true; value: ModelComparisonPreviewIncident } => result.available)
    .map((result) => result.value);
}
