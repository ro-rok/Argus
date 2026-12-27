/** Same-origin reads shared by every design preview. */
import type { RunRecord } from "./outcome";

export async function loadRun(experimentId: string, runId: string): Promise<RunRecord> {
  const response = await fetch(`/experiments/${encodeURIComponent(experimentId)}/diagnoses/${encodeURIComponent(runId)}/hypothesis.json`);
  if (!response.ok) throw new Error(`Request failed (${response.status}).`);
  const summary = (await response.json()) as { investigation_mode?: string; outcome?: RunRecord["outcome"] };
  return { mode: summary.investigation_mode === "gated" ? "gated" : "baseline", outcome: summary.outcome ?? null };
}
