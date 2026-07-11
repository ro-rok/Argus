import { describe, expect, it } from "vitest";
import { buildModelsLabView } from "@/lib/lab/models";
import { roleLabel } from "@/lib/homepage/model-comparison";
import type { ModelComparisonRow, ModelComparisonSummary } from "@/lib/investigation/comparison-types";
import type { M96ShadowComparisonByIncident, ModelValidationSummary } from "@/lib/investigation/lab-types";

import m93SummaryJson from "../public/showcase/model-validation/summary.json";
import m96SummaryJson from "../public/showcase/model-validation/m9_6_shadow_summary.json";
import m96ComparisonJson from "../public/showcase/comparisons/model_comparison_by_incident_m9_6.json";
import realInc003ReplayJson from "../public/showcase/incidents/REAL-INC-003/replay.json";

const m93Summary = m93SummaryJson as unknown as ModelValidationSummary;
const m96Summary = m96SummaryJson as unknown as ModelValidationSummary;
const m96Comparison = m96ComparisonJson as unknown as M96ShadowComparisonByIncident;
const realInc003Rows = (realInc003ReplayJson.model_comparison_summary as unknown as ModelComparisonSummary).rows as ModelComparisonRow[];

describe("roleLabel", () => {
  it("labels production as Production, gpt_oss as Experimental, and frontier as Shadow / semantic judge", () => {
    expect(roleLabel("production")).toBe("Production");
    expect(roleLabel("gpt_oss")).toBe("Experimental");
    expect(roleLabel("frontier")).toBe("Shadow / semantic judge");
  });

  it("never presents GPT-5.5 (frontier role) as a live production investigator", () => {
    const label = roleLabel("frontier");
    expect(label.toLowerCase()).not.toContain("production");
    expect(label.toLowerCase()).not.toContain("live investigator");
  });
});

describe("buildModelsLabView against the real bundled artifacts", () => {
  it("builds the M9.3 role summary with correct role labels", () => {
    const result = buildModelsLabView(m93Summary, m96Summary, realInc003Rows, m96Comparison);
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    const roles = result.value.m93RoleSummary.roles;
    const production = roles.find((r) => r.requestedRole === "production");
    const gptOss = roles.find((r) => r.requestedRole === "gpt_oss");
    const frontier = roles.find((r) => r.requestedRole === "frontier");
    expect(production?.roleLabel).toBe("Production");
    expect(gptOss?.roleLabel).toBe("Experimental");
    expect(frontier?.roleLabel).toBe("Shadow / semantic judge");
    expect(frontier?.modelId).toBe("gpt-5.5");
  });

  it("preserves the same-evidence comparison for REAL-INC-003 across all three models", () => {
    const result = buildModelsLabView(m93Summary, m96Summary, realInc003Rows, m96Comparison);
    if (!result.available) throw new Error("unreachable");
    const inc003 = result.value.perIncident.find((entry) => entry.incidentId === "REAL-INC-003");
    expect(inc003).toBeDefined();
    expect(inc003!.rows.length).toBeGreaterThanOrEqual(3);
    const roles = inc003!.rows.map((row) => row.requestedRole);
    expect(roles).toContain("production");
    expect(roles).toContain("gpt_oss");
    expect(roles).toContain("frontier");
  });

  it("surfaces gpt-oss's real citation-validity defect for REAL-INC-004 (unqualified evidence IDs)", () => {
    const result = buildModelsLabView(m93Summary, m96Summary, realInc003Rows, m96Comparison);
    if (!result.available) throw new Error("unreachable");
    const inc004 = result.value.perIncident.find((entry) => entry.incidentId === "REAL-INC-004");
    const gptOssRow = inc004?.rows.find((row) => row.requestedRole === "gpt_oss");
    expect(gptOssRow?.evidenceReferenceValid).toBe(false);
    expect(gptOssRow?.invalidEvidenceIds.length).toBeGreaterThan(0);
  });

  it("never computes a composite/ranked score across models (no 'rank' or 'score' field anywhere in the view)", () => {
    const result = buildModelsLabView(m93Summary, m96Summary, realInc003Rows, m96Comparison);
    if (!result.available) throw new Error("unreachable");
    const serialized = JSON.stringify(result.value);
    expect(serialized).not.toMatch(/"rank":/i);
    expect(serialized).not.toMatch(/"compositeScore"/i);
  });

  it("keeps the M9.6 shadow round labeled as additive, not a new baseline", () => {
    const result = buildModelsLabView(m93Summary, m96Summary, realInc003Rows, m96Comparison);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.m96ShadowRoleSummary.available).toBe(true);
    if (!result.value.m96ShadowRoleSummary.available) throw new Error("unreachable");
    expect(result.value.m96ShadowRoleSummary.value.note).toMatch(/does not supersede/i);
  });

  it("renders the M9.6 shadow summary as unavailable, not fabricated, when the artifact is missing", () => {
    const result = buildModelsLabView(m93Summary, null, realInc003Rows, m96Comparison);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.m96ShadowRoleSummary.available).toBe(false);
  });

  it("skipped llama_secondary rows remain excluded from per-incident rows (never fabricated as a fourth full result)", () => {
    const result = buildModelsLabView(m93Summary, m96Summary, realInc003Rows, m96Comparison);
    if (!result.available) throw new Error("unreachable");
    for (const comparison of result.value.perIncident) {
      expect(comparison.rows.some((row) => row.requestedRole === "llama_secondary")).toBe(false);
    }
  });
});
