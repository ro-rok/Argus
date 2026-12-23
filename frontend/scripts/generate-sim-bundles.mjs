#!/usr/bin/env node
/**
 * Writes the prepared simulations into ../experiments/. Deterministic: running
 * it again changes nothing. Needs a Node that can strip TypeScript types
 * (22.6+ with --experimental-strip-types).
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { exportBundle, simulate } from "../lib/experiments/simulate.ts";

const OUT = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "experiments");

export const PREPARED = [
  { scenario: "dependency_failure", service: "payment-service", severity: "high", durationSeconds: 120, seed: 11 },
  { scenario: "network_latency", service: "payment-service", severity: "high", durationSeconds: 120, seed: 23 },
  { scenario: "cpu_saturation", service: "product-catalog-service", severity: "high", durationSeconds: 120, seed: 37 },
  { scenario: "healthy", service: "checkout-service", severity: "low", durationSeconds: 120, seed: 41 },
];

for (const config of PREPARED) {
  const simulation = simulate(config);
  const folder = join(OUT, simulation.experimentId);
  mkdirSync(folder, { recursive: true });
  for (const [name, text] of Object.entries(await exportBundle(simulation))) {
    writeFileSync(join(folder, name), text);
  }
  console.log(folder);
}
