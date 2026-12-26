#!/usr/bin/env node
/**
 * Writes the frozen held-out bundles of ARGUS_HELDOUT_V1.
 *
 *   node backend/evaluations/heldout/generate.mjs
 *
 * Telemetry comes from the seeded simulator with seeds and severities that no
 * published or development case uses. Two cases remove or add telemetry
 * afterwards. Directory names and incident ids do not describe the fault.
 */
import { createHash } from "node:crypto";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { bundleFiles, simulate } from "../../../frontend/lib/experiments/simulate.ts";

const here = dirname(fileURLToPath(import.meta.url));
const OUT = join(here, "ARGUS_HELDOUT_V1");

const sim = (scenario, service, severity, durationSeconds, seed) => ({ scenario, service, severity, durationSeconds, seed });
const dropSeries = (metrics, keep) => ({ ...metrics, series: metrics.series.filter(keep) });

export const CASES = [
  { id: "heldout-01", category: "dependency_failure", expect: "cause", config: sim("dependency_failure", "payment-service", "medium", 120, 5301) },
  { id: "heldout-02", category: "network_latency_lower_severity", expect: "cause", config: sim("network_latency", "payment-service", "medium", 180, 6413) },
  { id: "heldout-03", category: "network_latency_other_edge", expect: "cause", config: sim("network_latency", "product-catalog-service", "high", 120, 7727) },
  { id: "heldout-04", category: "cpu_saturation", expect: "cause", config: sim("cpu_saturation", "payment-service", "medium", 120, 8839) },
  { id: "heldout-05", category: "healthy_alert", expect: "no_fault", config: sim("healthy", "checkout-service", "low", 180, 9041) },
  {
    // A healthy period with a recent, unrelated deploy on the alerting service:
    // the checkout runbooks and the deploy both suggest a cause that is not there.
    id: "heldout-06", category: "healthy_with_misleading_change", expect: "no_fault",
    config: sim("healthy", "checkout-service", "low", 120, 1259),
    edit: (files) => {
      files["deploys.json"] = `${JSON.stringify({ records: [{ service: "checkout-service", version: "v2.15.0", timestamp: "2026-01-01T12:00:30", author: "release-bot", commit_message: "refactor(checkout): promo-code lookup moved to a new cache layer" }] })}\n`;
    },
  },
  {
    // The gateway alerts, checkout refuses calls, and a benign gateway deploy
    // sits next to the alert.
    id: "heldout-07", category: "misleading_change_dependency", expect: "cause",
    config: sim("dependency_failure", "checkout-service", "high", 120, 2371),
    edit: (files) => {
      files["deploys.json"] = `${JSON.stringify({ records: [{ service: "gateway", version: "v1.9.0", timestamp: "2026-01-01T12:00:40", author: "release-bot", commit_message: "chore(gateway): tune client timeouts and log verbosity" }] })}\n`;
    },
  },
  {
    // Nothing about payment-service or the calls to it was recorded.
    id: "heldout-08", category: "missing_telemetry", expect: "abstain",
    config: sim("dependency_failure", "payment-service", "high", 120, 3583),
    edit: (files) => {
      const logs = files["logs.jsonl"].split("\n").filter(Boolean).map((line) => JSON.parse(line))
        .filter((record) => record.service !== "payment-service" && record.dependency !== "payment-service");
      files["logs.jsonl"] = `${logs.map((record) => JSON.stringify(record)).join("\n")}\n`;
      const metrics = JSON.parse(files["metrics.json"]);
      files["metrics.json"] = `${JSON.stringify(dropSeries(metrics, (s) => s.service !== "payment-service" && s.dependency !== "payment-service"))}\n`;
    },
  },
];

const digest = (text) => ({ sha256: createHash("sha256").update(text).digest("hex"), size_bytes: Buffer.byteLength(text) });

export function build(entry) {
  const simulation = simulate(entry.config);
  const files = bundleFiles(simulation);
  entry.edit?.(files);
  const truth = JSON.parse(files["ground_truth.json"]);
  files["ground_truth.json"] = `${JSON.stringify({ ...truth, expected_outcome: entry.expect, category: entry.category })}\n`;
  const manifest = {
    schema_version: "ARGUS_EXPERIMENT_V1",
    experiment_id: entry.id,
    origin: "simulated",
    title: entry.id,
    replayable: true,
    captured_at: simulation.timestamps[0],
    reproducibility: { generator: "argus-sim-1", config: entry.config, edited: Boolean(entry.edit) },
    telemetry: {
      logs: { available: true },
      metrics: { available: true },
      traces: { available: false, reason: "The simulator generates no distributed traces." },
    },
    models: [],
    files: Object.fromEntries(Object.entries(files).map(([name, text]) => [name, digest(text)])),
  };
  return { ...files, "manifest.json": `${JSON.stringify(manifest, null, 1)}\n` };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  for (const entry of CASES) {
    const folder = join(OUT, entry.id);
    mkdirSync(folder, { recursive: true });
    for (const [name, text] of Object.entries(build(entry))) writeFileSync(join(folder, name), text);
    console.log(entry.id, entry.category);
  }
}
