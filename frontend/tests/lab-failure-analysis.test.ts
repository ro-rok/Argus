import { describe, expect, it } from "vitest";
import { buildFailureAnalysisView } from "@/lib/lab/failure-analysis";
import type { ForensicPackage } from "@/lib/investigation/lab-types";
import type { ShowcaseEvidenceAppendix } from "@/lib/investigation/replay-types";

import forensicJson from "../public/showcase/incidents/REAL-INC-005/forensic.json";
import evidenceJson from "../public/showcase/incidents/REAL-INC-005/evidence.json";
import inc001ForensicJson from "../public/showcase/incidents/REAL-INC-001/forensic.json";

const forensic = forensicJson as unknown as ForensicPackage;
const evidence = evidenceJson as unknown as ShowcaseEvidenceAppendix;
const inc001Forensic = inc001ForensicJson as unknown as ForensicPackage;

describe("buildFailureAnalysisView against the real REAL-INC-005 artifacts", () => {
  it("builds the full six-step chain", () => {
    const result = buildFailureAnalysisView(forensic, evidence);
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.chain.map((step) => step.id)).toEqual([
      "missing-cpu-evidence",
      "retrieved-plausible-context",
      "adopted-wrong-mechanism",
      "cited-zero-match-evidence",
      "v2-passed",
      "v3-rejected",
    ]);
  });

  it("the zero-match log evidence is real and visible (match_count: 0 in the cited tool result)", () => {
    const result = buildFailureAnalysisView(forensic, evidence);
    if (!result.available) throw new Error("unreachable");
    const step = result.value.chain.find((s) => s.id === "cited-zero-match-evidence")!;
    expect(step.evidenceIds).toContain("incident:REAL-INC-005:tool:search_logs:obs-0");
    expect(step.narrative).toMatch(/match_count.*0/);
  });

  it("V2 structural pass and V3 semantic rejection are both present and distinct", () => {
    const result = buildFailureAnalysisView(forensic, evidence);
    if (!result.available) throw new Error("unreachable");
    const v2 = result.value.chain.find((s) => s.id === "v2-passed")!;
    const v3 = result.value.chain.find((s) => s.id === "v3-rejected")!;
    expect(v2.narrative.toLowerCase()).toContain("passed");
    expect(v3.narrative.toLowerCase()).toContain("unsupported");
  });

  it("labels forensic-inference steps distinctly from evaluator-result steps (provenance classes are not collapsed)", () => {
    const result = buildFailureAnalysisView(forensic, evidence);
    if (!result.available) throw new Error("unreachable");
    const classes = new Set(result.value.chain.map((step) => step.provenanceClass));
    expect(classes.has("evaluator_result")).toBe(true);
    expect(classes.has("artifact_derived")).toBe(true);
  });

  it("carries the forensic notes verbatim, without hidden chain-of-thought or invented reasoning", () => {
    const result = buildFailureAnalysisView(forensic, evidence);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.forensicNotes.length).toBeGreaterThan(0);
    expect(result.value.forensicNotes.some((note) => note.includes("REAL, NOTABLE FINDING"))).toBe(true);
  });

  it("refuses to build a chain for a forensic package from a different incident", () => {
    const result = buildFailureAnalysisView(inc001Forensic, evidence);
    expect(result.available).toBe(false);
    if (result.available) throw new Error("unreachable");
    expect(result.reason).toMatch(/REAL-INC-005/);
  });
});
