import { describe, expect, it } from "vitest";
import { buildEngineeringEvolution, buildFaultClasses, buildIncidentCorpus, ENGINEERING_EVOLUTION_ORDER, FAULT_CLASS_ORDER, type IncidentCorpusResult } from "@/lib/incidents/corpus";
import type { EngineeringEvolutionComparison, MultiScenarioComparison, RealInc005Falsification } from "@/lib/investigation/comparison-types";
import type { ShowcaseIncidentSummary, ShowcaseManifest } from "@/lib/investigation/replay-types";

import manifestJson from "../public/showcase/manifest.json";
import inc001Summary from "../public/showcase/incidents/REAL-INC-001/summary.json";
import inc002Summary from "../public/showcase/incidents/REAL-INC-002/summary.json";
import inc003Summary from "../public/showcase/incidents/REAL-INC-003/summary.json";
import inc004Summary from "../public/showcase/incidents/REAL-INC-004/summary.json";
import inc005Summary from "../public/showcase/incidents/REAL-INC-005/summary.json";
import evolutionJson from "../public/showcase/comparisons/real_inc_001_002_003_evolution.json";
import multiScenarioJson from "../public/showcase/comparisons/multi_scenario_real_incident_comparison.json";
import realInc005FalsificationJson from "../public/showcase/semantic-grounding/real-inc-005-falsification.json";

const manifest = manifestJson as unknown as ShowcaseManifest;
const evolution = evolutionJson as unknown as EngineeringEvolutionComparison;
const multiScenario = multiScenarioJson as unknown as MultiScenarioComparison;
const realInc005Falsification = realInc005FalsificationJson as unknown as RealInc005Falsification;

const summaries: Record<string, ShowcaseIncidentSummary> = {
  "REAL-INC-001": inc001Summary as unknown as ShowcaseIncidentSummary,
  "REAL-INC-002": inc002Summary as unknown as ShowcaseIncidentSummary,
  "REAL-INC-003": inc003Summary as unknown as ShowcaseIncidentSummary,
  "REAL-INC-004": inc004Summary as unknown as ShowcaseIncidentSummary,
  "REAL-INC-005": inc005Summary as unknown as ShowcaseIncidentSummary,
};

function resultId(result: IncidentCorpusResult): string {
  return result.status === "available" ? result.entry.incidentId : result.incidentId;
}

describe("Incident corpus against the real bundled showcase artifacts", () => {
  it("the manifest defines exactly the five accepted real incidents", () => {
    expect(manifest.incident_ids).toEqual(["REAL-INC-001", "REAL-INC-002", "REAL-INC-003", "REAL-INC-004", "REAL-INC-005"]);
  });

  it("buildIncidentCorpus resolves all five as available, in manifest order", () => {
    const results = buildIncidentCorpus({ manifest, summaries, multiScenario, falsifications: { "REAL-INC-005": realInc005Falsification } });
    expect(results).toHaveLength(5);
    expect(results.every((r) => r.status === "available")).toBe(true);
    expect(results.map(resultId)).toEqual(manifest.incident_ids);
  });

  it("buildEngineeringEvolution against the real comparison artifact orders REAL-INC-001, 002, 003 and cites real milestone tags", () => {
    const result = buildEngineeringEvolution(evolution, summaries);
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.map((s) => s.incidentId)).toEqual([...ENGINEERING_EVOLUTION_ORDER]);
    expect(result.value[0].milestoneTag).toEqual({ available: true, value: "m8.7" });
    expect(result.value[2].overallPass).toBe(true);
  });

  it("buildFaultClasses against the real comparison artifact orders REAL-INC-003, 004, 005 with real fault class labels", () => {
    const result = buildFaultClasses(multiScenario, summaries, { "REAL-INC-005": realInc005Falsification });
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.map((e) => e.incidentId)).toEqual([...FAULT_CLASS_ORDER]);
    expect(result.value.map((e) => e.faultClassLabel)).toEqual(["Hard dependency outage", "Downstream latency / timeout degradation", "Resource pressure / saturation"]);
  });

  it("REAL-INC-005's real wrong mechanism, structural pass, and semantic rejection are all preserved end to end", () => {
    const result = buildFaultClasses(multiScenario, summaries, { "REAL-INC-005": realInc005Falsification });
    if (!result.available) throw new Error("unreachable");
    const inc005 = result.value.find((e) => e.incidentId === "REAL-INC-005")!;
    expect(inc005.rootCauseComponent).toBe("product-catalog-service");
    expect(inc005.failureMechanism).toBe("Cache Layer Failure / Thundering Herd");
    expect(inc005.structuralGroundingResult).toBe(true);
    expect(inc005.semanticGroundingStatus).toEqual({ available: true, value: "unsupported" });
    expect(inc005.zeroMatchEvidenceCited).toEqual({ available: true, value: true });
    expect(inc005.v3OverallResult).toBe(false);
  });
});
