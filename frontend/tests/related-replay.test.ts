import { describe, expect, it } from "vitest";
import { findRelatedReplay } from "@/lib/incidents/related-replay";
import type { IncidentCorpusResult } from "@/lib/incidents/corpus";

function availableEntry(incidentId: string, services: string[]): IncidentCorpusResult {
  return {
    status: "available",
    entry: {
      incidentId,
      title: `${incidentId} title`,
      subtitle: "",
      services,
      scenarioId: "scenario",
      tags: [],
      knownLimitations: [],
      argusFinalStatus: null,
      overallPass: null,
      faultClass: { available: false, reason: "n/a" },
      rootCauseComponent: { available: false, reason: "n/a" },
      symptomComponent: { available: false, reason: "n/a" },
      failureMechanism: { available: false, reason: "n/a" },
      structuralGroundingResult: { available: false, reason: "n/a" },
      semanticGroundingStatus: { available: false, reason: "n/a" },
      zeroMatchEvidenceCited: { available: false, reason: "n/a" },
      productionModel: { available: false, reason: "n/a" },
      investigationGeneration: { available: false, reason: "n/a" },
      sourceAuthority: [],
      theaterHref: `/incidents/${incidentId}`,
    },
  };
}

describe("findRelatedReplay", () => {
  const corpus: IncidentCorpusResult[] = [
    availableEntry("REAL-INC-003", ["payment-gateway", "checkout-service"]),
    availableEntry("REAL-INC-004", ["inventory-service"]),
    { status: "unavailable", incidentId: "REAL-INC-999", reason: "No matching summary." },
  ];

  it("matches an exact, case-insensitive service name", () => {
    const result = findRelatedReplay("Checkout-Service", corpus);
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.incidentId).toBe("REAL-INC-003");
  });

  it("matches a substring in either direction", () => {
    const result = findRelatedReplay("checkout-service-v2", corpus);
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.incidentId).toBe("REAL-INC-003");
  });

  it("returns an honest unavailable result when no service overlaps, never guessing a nearest match", () => {
    const result = findRelatedReplay("totally-unrelated-service", corpus);
    expect(result.available).toBe(false);
  });

  it("returns an honest unavailable result for an empty service string", () => {
    const result = findRelatedReplay("   ", corpus);
    expect(result.available).toBe(false);
  });

  it("never matches against an unavailable corpus entry", () => {
    const result = findRelatedReplay("REAL-INC-999", corpus);
    expect(result.available).toBe(false);
  });
});
