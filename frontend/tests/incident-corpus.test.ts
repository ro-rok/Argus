import { describe, expect, it } from "vitest";
import { buildEngineeringEvolution, buildFaultClasses, buildIncidentCorpus, ENGINEERING_EVOLUTION_ORDER, FAULT_CLASS_ORDER, type IncidentCorpusResult } from "@/lib/incidents/corpus";
import type { ShowcaseIncidentSummary, ShowcaseManifest } from "@/lib/investigation/replay-types";
import type { EngineeringEvolutionComparison, EngineeringEvolutionEntry, MultiScenarioComparison, MultiScenarioComparisonEntry, RealInc005Falsification } from "@/lib/investigation/comparison-types";

const ALL_FIVE_IDS = ["REAL-INC-001", "REAL-INC-002", "REAL-INC-003", "REAL-INC-004", "REAL-INC-005"];

function resultId(result: IncidentCorpusResult): string {
  return result.status === "available" ? result.entry.incidentId : result.incidentId;
}

function manifest(incidentIds: string[]): ShowcaseManifest {
  return {
    contract_version: "ARGUS_SHOWCASE_PACKAGE_V1",
    schema_version: "ARGUS_SHOWCASE_MANIFEST_V1",
    demo_safe: true,
    incident_ids: incidentIds,
    model_validation_status: "present",
    known_limitations_count: 17,
  };
}

function summary(incidentId: string, overrides: Partial<ShowcaseIncidentSummary> = {}): ShowcaseIncidentSummary {
  return {
    contract_version: "ARGUS_SHOWCASE_PACKAGE_V1",
    schema_version: "ARGUS_SHOWCASE_INCIDENT_SUMMARY_V1",
    incident_id: incidentId,
    scenario_id: "chaos-001",
    title: `${incidentId}: fixture title`,
    subtitle: `${incidentId} fixture subtitle`,
    final_status: "completed",
    argus_incident_final_status: "completed",
    overall_pass: false,
    dimension_matches: {},
    services: ["checkout-service"],
    tags: ["real-incident", "m8.7"],
    source_hashes: {},
    demo_safe: true,
    known_limitations: [],
    ...overrides,
  };
}

function allFiveSummaries(): Record<string, ShowcaseIncidentSummary> {
  return {
    "REAL-INC-001": summary("REAL-INC-001", { tags: ["real-incident", "m8.7"] }),
    "REAL-INC-002": summary("REAL-INC-002", { tags: ["real-incident", "m8.8", "m8.9"] }),
    "REAL-INC-003": summary("REAL-INC-003", { overall_pass: true, tags: ["real-incident", "m8.10"] }),
    "REAL-INC-004": summary("REAL-INC-004", { scenario_id: "chaos-002", services: ["product-catalog-service"] }),
    "REAL-INC-005": summary("REAL-INC-005", { scenario_id: "chaos-003", services: ["product-catalog-service"], argus_incident_final_status: "escalated" }),
  };
}

function multiScenarioEntry(overrides: Partial<MultiScenarioComparisonEntry>): MultiScenarioComparisonEntry {
  return {
    incident_id: "REAL-INC-001",
    fault_class: "hard_dependency_outage",
    scenario_id: "chaos-001",
    root_cause_component: "checkout-service",
    symptom_component: "checkout-service",
    failure_mechanism: "Payment dependency timeout",
    grounding_result: true,
    v3_overall_result: false,
    production_model: "groq/llama-3.3-70b-versatile",
    replay_path: "incidents/REAL-INC-001/replay.json",
    evidence_coverage: { context_retrieved_events: 1, tool_result_events: 5, total_timeline_events: 19 },
    ...overrides,
  };
}

function fullMultiScenario(): MultiScenarioComparison {
  return {
    contract_version: "ARGUS_SHOWCASE_PACKAGE_V1",
    schema_version: "ARGUS_SHOWCASE_MULTI_SCENARIO_COMPARISON_V1",
    demo_safe: true,
    narrative: "fixture narrative",
    entries: [
      multiScenarioEntry({ incident_id: "REAL-INC-001", v3_overall_result: false }),
      multiScenarioEntry({ incident_id: "REAL-INC-002", root_cause_component: "payment-service", failure_mechanism: "unreachable or erroring" }),
      multiScenarioEntry({
        incident_id: "REAL-INC-003",
        root_cause_component: "payment-service",
        failure_mechanism: "payment-service is unreachable or erroring",
        v3_overall_result: true,
      }),
      multiScenarioEntry({
        incident_id: "REAL-INC-004",
        fault_class: "downstream_latency_timeout_degradation",
        scenario_id: "chaos-002",
        root_cause_component: "payment-service",
        failure_mechanism: "payment-service degradation",
      }),
      multiScenarioEntry({
        incident_id: "REAL-INC-005",
        fault_class: "resource_pressure_saturation",
        scenario_id: "chaos-003",
        root_cause_component: "product-catalog-service",
        symptom_component: "product-catalog-service",
        failure_mechanism: "Cache Layer Failure / Thundering Herd",
        grounding_result: true,
        v3_overall_result: false,
      }),
    ],
  };
}

function evolutionEntry(overrides: Partial<EngineeringEvolutionEntry>): EngineeringEvolutionEntry {
  return {
    incident_id: "REAL-INC-001",
    causal_contract_version: "ARGUS_REAL_INCIDENT_RUN_V1:chaos_match_summary",
    tool_query_contract_status: "predates_tool_query_contract",
    connection_failure_evidence_returned: null,
    root_cause_component_correct: false,
    failure_mechanism_correct: false,
    overall_pass: false,
    ...overrides,
  };
}

function fullEvolution(order: "forward" | "shuffled" = "forward"): EngineeringEvolutionComparison {
  const entries = [
    evolutionEntry({ incident_id: "REAL-INC-001" }),
    evolutionEntry({ incident_id: "REAL-INC-002", root_cause_component_correct: true, tool_query_contract_status: "boolean_style_query_invoked_pre_contract" }),
    evolutionEntry({ incident_id: "REAL-INC-003", root_cause_component_correct: true, failure_mechanism_correct: true, overall_pass: true, tool_query_contract_status: "fully_compliant_zero_rejections" }),
  ];
  return {
    contract_version: "ARGUS_SHOWCASE_PACKAGE_V1",
    schema_version: "ARGUS_SHOWCASE_COMPARISON_V1",
    demo_safe: true,
    narrative: "fixture narrative",
    entries: order === "shuffled" ? [entries[2], entries[0], entries[1]] : entries,
  };
}

function realInc005Falsification(): RealInc005Falsification {
  return {
    contract_version: "ARGUS_M9_7_REAL_INC_005_FALSIFICATION_V1",
    claim_under_test: "fixture",
    falsification_result: "PASS",
    generated_at_utc: "2026-07-09T20:31:12.180622+00:00",
    all_assertions: [],
    failure_mechanism: {
      asserted_value: "Cache Layer Failure / Thundering Herd",
      cited_supports_evidence_ids: ["incident:REAL-INC-005:tool:search_logs:obs-0"],
      v2_grounding_result: "grounded",
      v3_reason_codes: [
        "zero_match_evidence:incident:REAL-INC-005:tool:search_logs:obs-0",
        "semantic_judge_reason:The cited log search only shows zero matches. This absence does not establish that a cache layer failure or thundering herd occurred.",
      ],
      v3_semantic_support_status: "unsupported",
      v3_validator_provenance: "semantic_judge:gpt-5.5",
    },
  };
}

describe("buildIncidentCorpus", () => {
  it("exactly five accepted incidents exist when the manifest and summaries are complete", () => {
    const results = buildIncidentCorpus({
      manifest: manifest(ALL_FIVE_IDS),
      summaries: allFiveSummaries(),
      multiScenario: fullMultiScenario(),
      falsifications: {},
    });
    expect(results).toHaveLength(5);
    expect(results.every((r) => r.status === "available")).toBe(true);
    expect(results.map(resultId)).toEqual(ALL_FIVE_IDS);
  });

  it("no synthetic incident enters the corpus: an id absent from the manifest is never included even if a summary exists for it", () => {
    const summaries = allFiveSummaries();
    (summaries as Record<string, ShowcaseIncidentSummary>)["REAL-INC-006-EXPERIMENTAL"] = summary("REAL-INC-006-EXPERIMENTAL");
    const results = buildIncidentCorpus({ manifest: manifest(ALL_FIVE_IDS), summaries, multiScenario: fullMultiScenario(), falsifications: {} });
    expect(results.map(resultId)).not.toContain("REAL-INC-006-EXPERIMENTAL");
    expect(results).toHaveLength(5);
  });

  it("a duplicate incident id in the manifest is deduplicated, not double counted", () => {
    const results = buildIncidentCorpus({
      manifest: manifest([...ALL_FIVE_IDS, "REAL-INC-001"]),
      summaries: allFiveSummaries(),
      multiScenario: fullMultiScenario(),
      falsifications: {},
    });
    expect(results).toHaveLength(5);
  });

  it("an incident accepted by the manifest with no matching summary fails closed to an explicit unavailable result, never a fabricated entry", () => {
    const summaries = allFiveSummaries();
    delete (summaries as Record<string, ShowcaseIncidentSummary | undefined>)["REAL-INC-004"];
    const results = buildIncidentCorpus({ manifest: manifest(ALL_FIVE_IDS), summaries, multiScenario: fullMultiScenario(), falsifications: {} });
    const inc004 = results.find((r) => resultId(r) === "REAL-INC-004");
    expect(inc004?.status).toBe("unavailable");
    if (inc004?.status === "unavailable") {
      expect(inc004.reason.length).toBeGreaterThan(0);
    }
  });

  it("missing fault class comparison data remains unavailable, never fabricated as a false or zero value", () => {
    const results = buildIncidentCorpus({ manifest: manifest(ALL_FIVE_IDS), summaries: allFiveSummaries(), multiScenario: undefined, falsifications: {} });
    for (const result of results) {
      expect(result.status).toBe("available");
      if (result.status === "available") {
        expect(result.entry.faultClass.available).toBe(false);
        expect(result.entry.rootCauseComponent.available).toBe(false);
        expect(result.entry.structuralGroundingResult.available).toBe(false);
      }
    }
  });

  it("missing semantic grounding falsification data remains unavailable, never fabricated as 'supported'", () => {
    const results = buildIncidentCorpus({ manifest: manifest(ALL_FIVE_IDS), summaries: allFiveSummaries(), multiScenario: fullMultiScenario(), falsifications: {} });
    const inc005 = results.find((r) => r.status === "available" && r.entry.incidentId === "REAL-INC-005");
    expect(inc005?.status).toBe("available");
    if (inc005?.status === "available") {
      expect(inc005.entry.semanticGroundingStatus.available).toBe(false);
    }
  });

  it("REAL-INC-005 preserves the wrong mechanism failure (right service, wrong mechanism)", () => {
    const results = buildIncidentCorpus({
      manifest: manifest(ALL_FIVE_IDS),
      summaries: allFiveSummaries(),
      multiScenario: fullMultiScenario(),
      falsifications: { "REAL-INC-005": realInc005Falsification() },
    });
    const inc005 = results.find((r) => r.status === "available" && r.entry.incidentId === "REAL-INC-005");
    expect(inc005?.status).toBe("available");
    if (inc005?.status !== "available") throw new Error("unreachable");
    expect(inc005.entry.rootCauseComponent).toEqual({ available: true, value: "product-catalog-service" });
    expect(inc005.entry.failureMechanism).toEqual({ available: true, value: "Cache Layer Failure / Thundering Herd" });
  });

  it("REAL-INC-005's zero match evidence citation is never converted into positive semantic support", () => {
    const results = buildIncidentCorpus({
      manifest: manifest(ALL_FIVE_IDS),
      summaries: allFiveSummaries(),
      multiScenario: fullMultiScenario(),
      falsifications: { "REAL-INC-005": realInc005Falsification() },
    });
    const inc005 = results.find((r) => r.status === "available" && r.entry.incidentId === "REAL-INC-005");
    if (inc005?.status !== "available") throw new Error("unreachable");
    expect(inc005.entry.zeroMatchEvidenceCited).toEqual({ available: true, value: true });
    expect(inc005.entry.semanticGroundingStatus.available).toBe(true);
    if (inc005.entry.semanticGroundingStatus.available) {
      expect(inc005.entry.semanticGroundingStatus.value).not.toBe("supported");
      expect(inc005.entry.semanticGroundingStatus.value).toBe("unsupported");
    }
  });

  it("structural grounding (V2) and semantic grounding (V3) remain distinct fields, never merged into one verdict", () => {
    const results = buildIncidentCorpus({
      manifest: manifest(ALL_FIVE_IDS),
      summaries: allFiveSummaries(),
      multiScenario: fullMultiScenario(),
      falsifications: { "REAL-INC-005": realInc005Falsification() },
    });
    const inc005 = results.find((r) => r.status === "available" && r.entry.incidentId === "REAL-INC-005");
    if (inc005?.status !== "available") throw new Error("unreachable");
    expect(inc005.entry.structuralGroundingResult).toEqual({ available: true, value: true });
    expect(inc005.entry.semanticGroundingStatus).toEqual({ available: true, value: "unsupported" });
  });

  it("every available incident links to the existing Investigation Theater route", () => {
    const results = buildIncidentCorpus({ manifest: manifest(ALL_FIVE_IDS), summaries: allFiveSummaries(), multiScenario: fullMultiScenario(), falsifications: {} });
    for (const result of results) {
      if (result.status === "available") {
        expect(result.entry.theaterHref).toBe(`/incidents/${result.entry.incidentId}`);
      }
    }
  });

  it("fault class labels are artifact backed, not invented per call site", () => {
    const results = buildIncidentCorpus({ manifest: manifest(ALL_FIVE_IDS), summaries: allFiveSummaries(), multiScenario: fullMultiScenario(), falsifications: {} });
    const inc005 = results.find((r) => r.status === "available" && r.entry.incidentId === "REAL-INC-005");
    if (inc005?.status !== "available") throw new Error("unreachable");
    expect(inc005.entry.faultClass).toEqual({ available: true, value: { id: "resource_pressure_saturation", label: "Resource pressure / saturation" } });
  });
});

describe("buildEngineeringEvolution", () => {
  it("orders steps exactly REAL-INC-001, 002, 003 regardless of the source artifact's own array order", () => {
    const result = buildEngineeringEvolution(fullEvolution("shuffled"), allFiveSummaries());
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.map((s) => s.incidentId)).toEqual([...ENGINEERING_EVOLUTION_ORDER]);
  });

  it("fails closed to unavailable if any of the three canonical incidents is missing from the comparison artifact", () => {
    const evolution = fullEvolution("forward");
    evolution.entries = evolution.entries.filter((e) => e.incident_id !== "REAL-INC-002");
    const result = buildEngineeringEvolution(evolution, allFiveSummaries());
    expect(result.available).toBe(false);
  });

  it("fails closed to unavailable when the comparison artifact itself is missing", () => {
    const result = buildEngineeringEvolution(undefined, allFiveSummaries());
    expect(result.available).toBe(false);
  });

  it("cites a real milestone tag drawn from the incident's own accepted tags", () => {
    const result = buildEngineeringEvolution(fullEvolution("forward"), allFiveSummaries());
    if (!result.available) throw new Error("unreachable");
    const step1 = result.value.find((s) => s.incidentId === "REAL-INC-001");
    expect(step1?.milestoneTag).toEqual({ available: true, value: "m8.7" });
  });
});

describe("buildFaultClasses", () => {
  it("orders entries exactly REAL-INC-003, 004, 005 regardless of the source artifact's own array order", () => {
    const comparison = fullMultiScenario();
    comparison.entries = [comparison.entries[4], comparison.entries[0], comparison.entries[3], comparison.entries[2], comparison.entries[1]];
    const result = buildFaultClasses(comparison, allFiveSummaries(), { "REAL-INC-005": realInc005Falsification() });
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.map((e) => e.incidentId)).toEqual([...FAULT_CLASS_ORDER]);
  });

  it("fails closed to unavailable if one of the three canonical incidents is missing from the comparison artifact", () => {
    const comparison = fullMultiScenario();
    comparison.entries = comparison.entries.filter((e) => e.incident_id !== "REAL-INC-004");
    const result = buildFaultClasses(comparison, allFiveSummaries(), {});
    expect(result.available).toBe(false);
  });

  it("fault class labels for 003/004/005 are exactly hard dependency outage, downstream latency and timeout degradation, and resource pressure and saturation", () => {
    const result = buildFaultClasses(fullMultiScenario(), allFiveSummaries(), {});
    if (!result.available) throw new Error("unreachable");
    expect(result.value.map((e) => e.faultClassLabel)).toEqual(["Hard dependency outage", "Downstream latency / timeout degradation", "Resource pressure / saturation"]);
  });

  it("REAL-INC-005 keeps its wrong mechanism visible in the fault class comparison, not softened into a success", () => {
    const result = buildFaultClasses(fullMultiScenario(), allFiveSummaries(), { "REAL-INC-005": realInc005Falsification() });
    if (!result.available) throw new Error("unreachable");
    const inc005 = result.value.find((e) => e.incidentId === "REAL-INC-005");
    expect(inc005?.failureMechanism).toBe("Cache Layer Failure / Thundering Herd");
    expect(inc005?.structuralGroundingResult).toBe(true);
    expect(inc005?.semanticGroundingStatus).toEqual({ available: true, value: "unsupported" });
    expect(inc005?.zeroMatchEvidenceCited).toEqual({ available: true, value: true });
    expect(inc005?.v3OverallResult).toBe(false);
  });
});
