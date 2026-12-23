import { describe, expect, it } from "vitest";
import {
  DEPENDENCIES,
  SCENARIOS,
  SEVERITIES,
  bundleFiles,
  normalizeConfig,
  simulate,
  type ScenarioId,
  type Simulation,
  type SimulationConfig,
} from "@/lib/experiments/simulate";

const base: SimulationConfig = {
  scenario: "dependency_failure", service: "payment-service", severity: "medium", durationSeconds: 120, seed: 7,
};

const errorShare = (simulation: Simulation, service: string) => {
  const series = simulation.series.find((s) => s.kind === "http" && s.service === service);
  if (series?.kind !== "http") throw new Error("missing series");
  const window = [12, 36] as const;
  const sum = (values: number[]) => values.slice(...window).reduce((a, b) => a + b, 0);
  return sum(series.errors) / sum(series.requests);
};

describe("simulate", () => {
  it("is byte-identical for the same configuration and differs across seeds", () => {
    expect(bundleFiles(simulate(base))).toEqual(bundleFiles(simulate(base)));
    expect(bundleFiles(simulate({ ...base, seed: 8 }))["logs.jsonl"]).not.toBe(bundleFiles(simulate(base))["logs.jsonl"]);
  });

  it("gets worse with severity and propagates to callers only", () => {
    const shares = SEVERITIES.map((severity) => errorShare(simulate({ ...base, severity }), "checkout-service"));
    expect(shares[0]).toBeLessThan(shares[1]);
    expect(shares[1]).toBeLessThan(shares[2]);
    const worst = simulate({ ...base, severity: "high" });
    expect(errorShare(worst, "gateway")).toBeGreaterThan(0.3);
    expect(errorShare(worst, "product-catalog-service")).toBe(0);
  });

  it("derives metrics from the same requests as the logs", () => {
    const simulation = simulate(base);
    for (const series of simulation.series) {
      if (series.kind === "utilization") continue;
      const message = series.kind === "http" ? "http_request" : "dependency_call";
      const lines = simulation.logs.filter(
        (l) => l.service === series.service && l.message === message && (series.kind === "http" || l.dependency === series.dependency),
      );
      expect(series.requests.reduce((a, b) => a + b, 0)).toBe(lines.length);
    }
  });

  it("keeps a healthy run clearly different from a fault", () => {
    const healthy = simulate({ ...base, scenario: "healthy", service: "checkout-service" });
    expect(healthy.groundTruth.expected_root_cause_component).toBeNull();
    expect(errorShare(healthy, "checkout-service")).toBeLessThan(0.05);
    expect(healthy.events.map((e) => e.type)).toEqual(["alert_ready"]);
    expect(healthy.logs.some((l) => l.message === "dependency_call" && l.status_code !== 200 && l.dependency === "payment-service")).toBe(false);
  });

  it("puts no answer in anything the agent reads", () => {
    for (const scenario of Object.keys(SCENARIOS) as ScenarioId[]) {
      for (const service of SCENARIOS[scenario].services) {
        const files = bundleFiles(simulate({ ...base, scenario, service }));
        const visible = files["alert.json"] + files["logs.jsonl"] + files["metrics.json"] + files["deploys.json"];
        for (const word of ["fault", "inject", "saturat", "refused", "severity", "root_cause", scenario]) {
          expect(visible.toLowerCase(), `${scenario} ${service} ${word}`).not.toContain(word);
        }
      }
    }
  });

  it("only alerts on the faulted service or one that calls it", () => {
    for (const scenario of ["dependency_failure", "network_latency"] as const) {
      for (const service of SCENARIOS[scenario].services) {
        const { alert } = simulate({ ...base, scenario, service });
        expect(DEPENDENCIES.some(([caller, callee]) => caller === alert.service && callee === service)).toBe(true);
      }
    }
  });

  it("clamps untrusted configuration", () => {
    const config = normalizeConfig({
      scenario: "nope" as ScenarioId, service: "x" as never, severity: "extreme" as never, durationSeconds: 1e9, seed: -5,
    });
    expect(config).toEqual({ scenario: "healthy", service: "checkout-service", severity: "medium", durationSeconds: 300, seed: 0 });
  });
});
