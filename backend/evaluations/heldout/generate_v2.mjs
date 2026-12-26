#!/usr/bin/env node
/**
 * Writes the frozen held-out bundles of ARGUS_HELDOUT_V2.
 *
 *   node backend/evaluations/heldout/generate_v2.mjs
 *
 * Seeds, severities and durations that no earlier set, published experiment or
 * development case uses. Half the set asks whether a fault is invented.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "./generate.mjs";

const OUT = join(dirname(fileURLToPath(import.meta.url)), "ARGUS_HELDOUT_V2");

const sim = (scenario, service, severity, durationSeconds, seed) => ({ scenario, service, severity, durationSeconds, seed });
const deploy = (service, at, message) =>
  `${JSON.stringify({ records: [{ service, version: "v3.1.0", timestamp: at, author: "release-bot", commit_message: message }] })}\n`;

/** Removes the chosen records and series, as if they had never been collected. */
function withhold(files, service, { calls }) {
  const gone = (r) => r.service === service || (calls && r.dependency === service);
  const logs = files["logs.jsonl"].split("\n").filter(Boolean).map((line) => JSON.parse(line)).filter((r) => !gone(r));
  files["logs.jsonl"] = `${logs.map((r) => JSON.stringify(r)).join("\n")}\n`;
  const metrics = JSON.parse(files["metrics.json"]);
  files["metrics.json"] = `${JSON.stringify({ ...metrics, series: metrics.series.filter((s) => !gone(s)) })}\n`;
}

export const CASES = [
  { id: "v2-01", category: "dependency_failure_low", expect: "cause", config: sim("dependency_failure", "product-catalog-service", "low", 180, 11027) },
  { id: "v2-02", category: "network_latency_high", expect: "cause", config: sim("network_latency", "payment-service", "high", 180, 12241) },
  { id: "v2-03", category: "cpu_saturation_on_alerting_service", expect: "cause", config: sim("cpu_saturation", "checkout-service", "high", 120, 13367) },
  { id: "v2-04", category: "healthy_blip", expect: "no_fault", config: sim("healthy", "checkout-service", "low", 300, 14489) },
  {
    id: "v2-05", category: "healthy_with_dependency_deploy", expect: "no_fault", config: sim("healthy", "checkout-service", "low", 180, 15511),
    edit: (files) => { files["deploys.json"] = deploy("payment-service", "2026-01-01T12:00:35", "feat(payment): new retry policy for the card processor"); },
  },
  {
    // The blip again, with nothing recorded about the service behind checkout.
    id: "v2-06", category: "healthy_partly_observed", expect: "no_fault", config: sim("healthy", "checkout-service", "low", 180, 16633),
    edit: (files) => withhold(files, "payment-service", { calls: false }),
  },
  {
    // The failed service recorded nothing, but its caller's calls to it did.
    id: "v2-07", category: "failed_service_silent", expect: "cause", config: sim("dependency_failure", "payment-service", "medium", 180, 17749),
    edit: (files) => withhold(files, "payment-service", { calls: false }),
  },
  {
    // Neither the slow service nor any call to it was recorded.
    id: "v2-08", category: "missing_telemetry_latency", expect: "abstain", config: sim("network_latency", "payment-service", "high", 120, 18859),
    edit: (files) => withhold(files, "payment-service", { calls: true }),
  },
];

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  for (const entry of CASES) {
    const folder = join(OUT, entry.id);
    mkdirSync(folder, { recursive: true });
    for (const [name, text] of Object.entries(build(entry))) writeFileSync(join(folder, name), text);
    console.log(entry.id, entry.category);
  }
}
