import { describe, expect, it } from "vitest";
import { findRelatedReplay, isRelatedReplayEligible } from "@/lib/incidents/related-replay";
import { InvestigationApiError } from "@/lib/api/investigations";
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

  it("matches with surrounding whitespace trimmed", () => {
    const result = findRelatedReplay("  checkout-service  ", corpus);
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.incidentId).toBe("REAL-INC-003");
  });

  it("does not match a partial, generic service fragment (tightened from prior bidirectional substring matching)", () => {
    const result = findRelatedReplay("checkout-service-v2", corpus);
    expect(result.available).toBe(false);
  });

  it("does not match a service against an unrelated corpus entry", () => {
    const result = findRelatedReplay("inventory-service-worker", corpus);
    expect(result.available).toBe(false);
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

describe("isRelatedReplayEligible", () => {
  it("is eligible for a 502 backend-unavailable error", () => {
    expect(isRelatedReplayEligible(new InvestigationApiError("Backend is unreachable.", 502))).toBe(true);
  });

  it("is eligible for a 503 queue-unavailable error", () => {
    expect(isRelatedReplayEligible(new InvestigationApiError("Failed to enqueue investigation", 503))).toBe(true);
  });

  it("is never eligible for a 409 duplicate-incident conflict", () => {
    expect(isRelatedReplayEligible(new InvestigationApiError("Incident 'INC-DUP' already exists", 409))).toBe(false);
  });

  it("is never eligible for a client validation failure", () => {
    expect(isRelatedReplayEligible(new InvestigationApiError("decision must be 'approved' or 'rejected'", 422))).toBe(false);
  });

  it("is never eligible for an arbitrary internal error", () => {
    expect(isRelatedReplayEligible(new InvestigationApiError("Internal server error", 500))).toBe(false);
  });

  it("is never eligible for a non-API error", () => {
    expect(isRelatedReplayEligible(new Error("something else"))).toBe(false);
  });
});
