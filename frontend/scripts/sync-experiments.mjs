#!/usr/bin/env node
/**
 * Publishes ../experiments/ into public/experiments/ with an index.json; run it
 * after adding or diagnosing a bundle. A test fails if the published copy is stale.
 *
 * featured-runs.json selects which experiments and runs are published. Prompt
 * text is left out: the judge request is not copied, and traces lose their
 * prompt fields. Everything else is copied unchanged, and ../experiments/ keeps
 * the full record.
 */
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, relative, sep } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { failuresText } from "./collect-failures.mjs";

const here = dirname(fileURLToPath(import.meta.url));
export const SOURCE = join(here, "..", "..", "experiments");
export const TARGET = join(here, "..", "public", "experiments");
export const FEATURED = JSON.parse(readFileSync(join(here, "..", "featured-runs.json"), "utf-8")).experiments;

export const SCORES_SOURCE = join(here, "..", "..", "backend", "evaluations", "heldout", "results", "scores.json");
export const SCORES_TARGET = join(here, "..", "public", "evaluations", "heldout.json");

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
    verdicts,
    rootCauseOutcome: recorded
      ? recorded.root_cause_component_correct ? "correct" : "incorrect"
      : evaluation.root_cause_component?.outcome ?? "not scored",
    toolCalls: evidence.tool_evidence.length,
    inputTokens: total("input_tokens"),
    outputTokens: total("output_tokens"),
    costUsd: trace.usage?.estimated_cost_usd ?? null,
    durationSeconds: trace.duration_seconds ?? null,
    // The judge request is prompt text, so it is never published.
    hasJudgeRequest: false,
    hasSemantic: existsSync(join(folder, "semantic.json")),
  };
}

export function buildIndex(source = SOURCE, featured = FEATURED) {
  return readdirSync(source, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && entry.name in featured && existsSync(join(source, entry.name, "manifest.json")))
    .map((entry) => {
      const root = join(source, entry.name);
      const manifest = readJson(join(root, "manifest.json"));
      const alert = readJson(join(root, "alert.json"));
      const diagnosesDir = join(root, "diagnoses");
      const diagnoses = existsSync(diagnosesDir)
        ? readdirSync(diagnosesDir)
            .filter((id) => featured[entry.name].includes(id) && optional(join(diagnosesDir, id, "audit.json")))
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

/** The files to publish, relative to experiments/, each with its published text. */
export function publishedFiles(source = SOURCE, featured = FEATURED) {
  const files = new Map();
  for (const experiment of Object.keys(featured)) {
    const root = join(source, experiment);
    for (const entry of readdirSync(root, { recursive: true, withFileTypes: true })) {
      if (!entry.isFile()) continue;
      const file = relative(source, join(entry.parentPath, entry.name)).split(sep).join("/");
      const [, folder, run, name] = file.split("/");
      if (folder === "diagnoses" && (!featured[experiment].includes(run) || name === "judge_request.json")) continue;
      const text = readFileSync(join(source, file), "utf-8");
      files.set(file, folder === "diagnoses" && name === "trace.json" ? withoutPrompts(text) : text);
    }
  }
  return files;
}

function withoutPrompts(text) {
  const trace = JSON.parse(text);
  delete trace.prompt_trace;
  delete trace.investigation_guidance_version;
  return `${JSON.stringify(trace, null, 1)}\n`;
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  rmSync(TARGET, { recursive: true, force: true });
  for (const [file, text] of publishedFiles()) {
    mkdirSync(dirname(join(TARGET, file)), { recursive: true });
    writeFileSync(join(TARGET, file), text);
  }
  const entries = buildIndex();
  writeFileSync(join(TARGET, "index.json"), indexText(entries));
  console.log(`published ${entries.length} experiments`);
  // The held-out scores are published as written by evaluations.heldout.run.
  mkdirSync(dirname(SCORES_TARGET), { recursive: true });
  writeFileSync(SCORES_TARGET, readFileSync(SCORES_SOURCE, "utf-8"));
  writeFileSync(join(dirname(SCORES_TARGET), "failures.json"), failuresText());
}
