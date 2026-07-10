import { describe, expect, it } from "vitest";
import { computeHeadlineMetrics } from "@/lib/homepage/metrics";
import type { ShowcaseIncidentSummary, ShowcaseManifest } from "@/lib/investigation/replay-types";
import type { SemanticGroundingEvalSummary } from "@/lib/investigation/comparison-types";
import manifestJson from "../public/showcase/manifest.json";
import realInc001Summary from "../public/showcase/incidents/REAL-INC-001/summary.json";
import realInc002Summary from "../public/showcase/incidents/REAL-INC-002/summary.json";
import realInc003Summary from "../public/showcase/incidents/REAL-INC-003/summary.json";
import realInc004Summary from "../public/showcase/incidents/REAL-INC-004/summary.json";
import realInc005Summary from "../public/showcase/incidents/REAL-INC-005/summary.json";
import groundingSummaryJson from "../public/showcase/semantic-grounding/eval-summary.json";

const manifest = manifestJson as unknown as ShowcaseManifest;
const groundingSummary = groundingSummaryJson as unknown as SemanticGroundingEvalSummary;
const summaries = [realInc001Summary, realInc002Summary, realInc003Summary, realInc004Summary, realInc005Summary] as unknown as ShowcaseIncidentSummary[];

describe("computeHeadlineMetrics against the real bundled artifacts", () => {
  it("derives all four figures from the real artifacts, with correct denominators", () => {
    const metrics = computeHeadlineMetrics(manifest, summaries, groundingSummary);
    const byId = Object.fromEntries(metrics.map((metric) => [metric.id, metric]));

    expect(byId["real-incidents"].value).toBe("5");
    expect(byId["fault-classes"].value).toBe("3");
    expect(byId["false-support"].value).toBe("0 / 19");
    expect(byId["limitations"].value).toBe(String(manifest.known_limitations_count));
  });

  it("never hardcodes a fallback number -- recomputes fault-class count from whatever summaries are actually passed", () => {
    const onlyChaos001 = summaries.filter((summary) => summary.scenario_id === "chaos-001");
    const metrics = computeHeadlineMetrics(manifest, onlyChaos001, groundingSummary);
    const faultClasses = metrics.find((metric) => metric.id === "fault-classes");
    expect(faultClasses?.value).toBe("1");
  });

  it("attaches a real source note to every metric (no metric without provenance)", () => {
    const metrics = computeHeadlineMetrics(manifest, summaries, groundingSummary);
    for (const metric of metrics) {
      expect(metric.sourceNote.length).toBeGreaterThan(0);
    }
  });
});
