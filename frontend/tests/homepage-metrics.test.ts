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
const [inc001, inc002, inc003, inc004, inc005] = [
  realInc001Summary,
  realInc002Summary,
  realInc003Summary,
  realInc004Summary,
  realInc005Summary,
] as unknown as ShowcaseIncidentSummary[];
const summaries = [inc001, inc002, inc003, inc004, inc005];

describe("computeHeadlineMetrics against the real bundled artifacts", () => {
  it("derives all four figures from the real artifacts, with correct denominators", () => {
    const result = computeHeadlineMetrics(manifest, summaries, groundingSummary);
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    const byId = Object.fromEntries(result.value.map((metric) => [metric.id, metric]));

    expect(byId["real-incidents"].value).toBe("5");
    expect(byId["fault-classes"].value).toBe("3");
    expect(byId["false-support"].value).toBe("0 / 13");
    expect(byId["limitations"].value).toBe(String(manifest.known_limitations_count));
  });

  it("attaches a real source note to every metric (no metric without provenance)", () => {
    const result = computeHeadlineMetrics(manifest, summaries, groundingSummary);
    if (!result.available) throw new Error("unreachable");
    for (const metric of result.value) {
      expect(metric.sourceNote.length).toBeGreaterThan(0);
    }
  });
});

describe("false-support denominator", () => {
  it("total case_count is 19", () => {
    expect(groundingSummary.case_count).toBe(19);
  });

  it("false-support denominator (confusion_matrix rows where expected != 'supported') is 13, not 19", () => {
    const result = computeHeadlineMetrics(manifest, summaries, groundingSummary);
    if (!result.available) throw new Error("unreachable");
    const falseSupport = result.value.find((metric) => metric.id === "false-support");
    expect(falseSupport?.value).toBe("0 / 13");
  });

  it("the denominator is not the total case count", () => {
    const result = computeHeadlineMetrics(manifest, summaries, groundingSummary);
    if (!result.available) throw new Error("unreachable");
    const falseSupport = result.value.find((metric) => metric.id === "false-support");
    expect(falseSupport?.value).not.toContain(String(groundingSummary.case_count));
  });

  it("the denominator is derived from confusion_matrix, not a hardcoded 13 -- changing the artifact changes the rendered value", () => {
    const widenedGroundingSummary: SemanticGroundingEvalSummary = {
      ...groundingSummary,
      confusion_matrix: [...groundingSummary.confusion_matrix, { actual: "unsupported", count: 1, expected: "unsupported" }],
    };
    const result = computeHeadlineMetrics(manifest, summaries, widenedGroundingSummary);
    if (!result.available) throw new Error("unreachable");
    const falseSupport = result.value.find((metric) => metric.id === "false-support");
    expect(falseSupport?.value).toBe("0 / 14");
  });

  it("fails closed rather than rendering a zero/missing denominator when confusion_matrix has no non-supported-expected rows", () => {
    const allSupportedGroundingSummary: SemanticGroundingEvalSummary = {
      ...groundingSummary,
      confusion_matrix: [{ actual: "supported", count: 19, expected: "supported" }],
    };
    const result = computeHeadlineMetrics(manifest, summaries, allSupportedGroundingSummary);
    expect(result.available).toBe(false);
  });
});

describe("corpus completeness", () => {
  it("a complete, manifest-aligned set of summaries is available", () => {
    const result = computeHeadlineMetrics(manifest, summaries, groundingSummary);
    expect(result.available).toBe(true);
  });

  it("a different ordering of the same complete set is still available, with an unchanged fault-class count", () => {
    const reordered = [inc005, inc003, inc001, inc004, inc002];
    const result = computeHeadlineMetrics(manifest, reordered, groundingSummary);
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    const faultClasses = result.value.find((metric) => metric.id === "fault-classes");
    expect(faultClasses?.value).toBe("3");
  });

  it("a missing manifest incident fails closed rather than silently computing a partial fault-class count", () => {
    const missingOne = summaries.filter((summary) => summary.incident_id !== "REAL-INC-005");
    const result = computeHeadlineMetrics(manifest, missingOne, groundingSummary);
    expect(result.available).toBe(false);
    if (result.available) throw new Error("unreachable");
    expect(result.reason).toMatch(/REAL-INC-005/);
  });

  it("an extra summary not present in the manifest fails closed", () => {
    const extraSummary: ShowcaseIncidentSummary = { ...inc001, incident_id: "REAL-INC-999" };
    const withExtra = [...summaries, extraSummary];
    const result = computeHeadlineMetrics(manifest, withExtra, groundingSummary);
    expect(result.available).toBe(false);
    if (result.available) throw new Error("unreachable");
    expect(result.reason).toMatch(/REAL-INC-999/);
  });

  it("a duplicated summary fails closed", () => {
    const withDuplicate = [...summaries, inc001];
    const result = computeHeadlineMetrics(manifest, withDuplicate, groundingSummary);
    expect(result.available).toBe(false);
    if (result.available) throw new Error("unreachable");
    expect(result.reason).toMatch(/Duplicate/i);
  });
});
