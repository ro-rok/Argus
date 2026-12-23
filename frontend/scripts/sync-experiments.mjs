#!/usr/bin/env node
/**
 * Publishes ../experiments/ into public/experiments/ with an index.json.
 * A plain copy plus a summary; run it after adding or diagnosing a bundle.
 * A test fails if the published copy is stale.
 */
import { cpSync, existsSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
export const SOURCE = join(here, "..", "..", "experiments");
export const TARGET = join(here, "..", "public", "experiments");

const readJson = (path) => JSON.parse(readFileSync(path, "utf-8"));
const optional = (path) => (existsSync(path) ? readJson(path) : null);

function summarizeDiagnosis(folder, id) {
  const trace = readJson(join(folder, "trace.json"));
  const audit = readJson(join(folder, "audit.json"));
  const evidence = readJson(join(folder, "evidence.json"));
  const evaluation = readJson(join(folder, "evaluation.json"));
  const verdicts = {};
  for (const claim of audit.claims) verdicts[claim.verdict] = (verdicts[claim.verdict] ?? 0) + 1;
  const byModel = trace.usage?.by_model ?? null;
  const total = (key) => (byModel ? Object.values(byModel).reduce((sum, row) => sum + row[key], 0) : null);
  const recorded = evaluation.recorded_dimension_matches;
  return {
    id,
    models: byModel ? Object.keys(byModel).join(", ") : String(trace.model?.model ?? trace.model?.primary ?? trace.model ?? "not captured"),
    promptVersion: trace.investigation_guidance_version ?? (trace.prompt_trace?.v4 ? "v4" : "as recorded"),
    verdicts,
    rootCauseOutcome: recorded
      ? recorded.root_cause_component_correct ? "correct" : "incorrect"
      : evaluation.root_cause_component?.outcome ?? "not scored",
    toolCalls: evidence.tool_evidence.length,
    inputTokens: total("input_tokens"),
    outputTokens: total("output_tokens"),
    costUsd: trace.usage?.estimated_cost_usd ?? null,
    durationSeconds: trace.duration_seconds ?? null,
    hasJudgeRequest: existsSync(join(folder, "judge_request.json")),
    hasSemantic: existsSync(join(folder, "semantic.json")),
  };
}

export function buildIndex(source = SOURCE) {
  return readdirSync(source, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && existsSync(join(source, entry.name, "manifest.json")))
    .map((entry) => {
      const root = join(source, entry.name);
      const manifest = readJson(join(root, "manifest.json"));
      const alert = readJson(join(root, "alert.json"));
      const diagnosesDir = join(root, "diagnoses");
      const diagnoses = existsSync(diagnosesDir)
        ? readdirSync(diagnosesDir)
            .filter((id) => optional(join(diagnosesDir, id, "audit.json")))
            .sort()
            .map((id) => summarizeDiagnosis(join(diagnosesDir, id), id))
        : [];
      return {
        id: manifest.experiment_id,
        origin: manifest.origin,
        capturedAt: manifest.captured_at,
        service: alert.service,
        alertText: alert.alert_text,
        incidentId: alert.incident_id,
        hasLogs: Boolean(manifest.telemetry.logs?.available),
        hasMetrics: Boolean(manifest.telemetry.metrics?.available),
        diagnoses,
      };
    })
    .sort((a, b) => a.id.localeCompare(b.id));
}

export const indexText = (entries) => `${JSON.stringify({ experiments: entries }, null, 1)}\n`;

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  rmSync(TARGET, { recursive: true, force: true });
  cpSync(SOURCE, TARGET, { recursive: true });
  const entries = buildIndex();
  writeFileSync(join(TARGET, "index.json"), indexText(entries));
  console.log(`published ${entries.length} experiments`);
}
