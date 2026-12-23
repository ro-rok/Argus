import { describe, expect, it } from "vitest";
import type { IncidentRecordDTO } from "@/lib/investigation/incident-types";
import type { IncidentCorpusResult } from "@/lib/incidents/corpus";
import {
  buildInvestigationIndex,
  countLiveStatuses,
  filterInvestigations,
  filtersToSearchParams,
  formatConfidence,
  formatRelativeTime,
  liveIncidentToEntry,
  parseFilters,
  DEFAULT_FILTERS,
} from "@/lib/workspace/investigation-index";
import { available, unavailable } from "@/lib/investigation/projection-types";

function live(overrides: Partial<IncidentRecordDTO>): IncidentRecordDTO {
  return {
    incident_id: "INC-1",
    alert_text: "PagerDuty P1: checkout-service 5xx rate above threshold\nsecond line",
    service: "checkout-service",
    symptoms: ["5xx spike"],
    thread_id: "t",
    status: "investigating",
    severity: "",
    hypothesis: "",
    confidence: 0,
    confidence_components: {},
    supported_claims: [],
    contradicted_claims: [],
    missing_evidence: [],
    evidence: [],
    evidence_rounds: 0,
    proposed_action: {},
    recovery_criteria: {},
    approval_decision: "",
    execution_result: {},
    recovery_check_result: {},
    resolution_status: "",
    trust_level: "",
    postmortem: "",
    kb_doc_id: "",
    state: {},
    interrupt: null,
    created_at: "2026-11-23T10:00:00Z",
    updated_at: "2026-11-23T10:00:00Z",
    ...overrides,
  };
}

function corpusEntry(id: string, overallPass: boolean | null): IncidentCorpusResult {
  return {
    status: "available",
    entry: {
      incidentId: id,
      title: `${id}: title`,
      subtitle: "subtitle",
      services: ["product-catalog-service"],
      scenarioId: "chaos-003",
      tags: ["rag-priming"],
      knownLimitations: [],
      argusFinalStatus: "escalated",
      overallPass,
      faultClass: available({ id: "resource_pressure_saturation", label: "Resource pressure / saturation" }),
      rootCauseComponent: available("product-catalog-service"),
      symptomComponent: available("product-catalog-service"),
      failureMechanism: available("x"),
      structuralGroundingResult: available(true),
      semanticGroundingStatus: unavailable("none"),
      zeroMatchEvidenceCited: unavailable("none"),
      productionModel: available("m"),
      investigationGeneration: unavailable("none"),
      sourceAuthority: [],
      theaterHref: `/incidents/${id}`,
    },
  };
}

describe("investigation index", () => {
  it("never reports a confidence before a hypothesis exists", () => {
    expect(liveIncidentToEntry(live({ confidence: 0, hypothesis: "" })).confidence).toBeNull();
    expect(liveIncidentToEntry(live({ confidence: 0.62, hypothesis: "db pool exhausted" })).confidence).toBe(0.62);
  });

  it("uses the first alert line as the title and keeps an empty severity as null", () => {
    const entry = liveIncidentToEntry(live({}));
    expect(entry.title).toBe("PagerDuty P1: checkout-service 5xx rate above threshold");
    expect(entry.severity).toBeNull();
  });

  it("fails an unknown live status safe to 'other' with its raw label", () => {
    const entry = liveIncidentToEntry(live({ status: "mystery" }));
    expect(entry.statusGroup).toBe("other");
    expect(entry.badge).toEqual({ status: "not_assessable", label: "mystery" });
  });

  it("orders live entries newest first, then the corpus in manifest order, and drops unavailable corpus results", () => {
    const index = buildInvestigationIndex(
      [live({ incident_id: "OLD", updated_at: "2026-11-01T00:00:00Z" }), live({ incident_id: "NEW", updated_at: "2026-11-20T00:00:00Z" })],
      [corpusEntry("REAL-INC-001", false), { status: "unavailable", incidentId: "REAL-INC-002", reason: "missing" }, corpusEntry("REAL-INC-003", true)],
    );
    expect(index.map((entry) => entry.id)).toEqual(["NEW", "OLD", "REAL-INC-001", "REAL-INC-003"]);
    expect(index[2].evaluation).toBe("failed");
    expect(index[3].evaluation).toBe("passed");
  });

  it("filters by source, status group, service, and AND-ed query terms", () => {
    const index = buildInvestigationIndex(
      [live({ incident_id: "A", status: "pending_approval" }), live({ incident_id: "B", status: "failed", service: "payment-service" })],
      [corpusEntry("REAL-INC-005", false)],
    );
    expect(filterInvestigations(index, { ...DEFAULT_FILTERS, source: "live" }).map((e) => e.id)).toEqual(["A", "B"]);
    expect(filterInvestigations(index, { ...DEFAULT_FILTERS, status: "awaiting_approval" }).map((e) => e.id)).toEqual(["A"]);
    expect(filterInvestigations(index, { ...DEFAULT_FILTERS, service: "payment-service" }).map((e) => e.id)).toEqual(["B"]);
    expect(filterInvestigations(index, { ...DEFAULT_FILTERS, q: "resource saturation" }).map((e) => e.id)).toEqual(["REAL-INC-005"]);
    expect(filterInvestigations(index, { ...DEFAULT_FILTERS, q: "resource checkout" })).toEqual([]);
  });

  it("counts live statuses and ignores the corpus", () => {
    const index = buildInvestigationIndex(
      [live({ status: "queued" }), live({ status: "investigating" }), live({ status: "pending_approval" }), live({ status: "failed" })],
      [corpusEntry("REAL-INC-001", true)],
    );
    expect(countLiveStatuses(index)).toEqual({ total: 4, active: 2, awaitingApproval: 1, escalated: 0, failed: 1, completed: 0 });
  });

  it("round-trips filters through URL params and rejects unknown values", () => {
    const params = filtersToSearchParams({ q: " db ", source: "live", status: "failed", service: "x" });
    expect(params.toString()).toBe("q=db&source=live&status=failed&service=x");
    expect(parseFilters(params)).toEqual({ q: "db", source: "live", status: "failed", service: "x" });
    expect(parseFilters(new URLSearchParams("source=bogus&status=nope"))).toEqual(DEFAULT_FILTERS);
  });

  it("formats relative time and confidence without inventing values", () => {
    const now = Date.parse("2026-11-23T12:00:00Z");
    expect(formatRelativeTime("2026-11-23T11:57:00Z", now)).toBe("3m ago");
    expect(formatRelativeTime("not a date", now)).toBeNull();
    expect(formatConfidence(0.734)).toBe("73%");
    expect(formatConfidence(null)).toBeNull();
    expect(formatConfidence(7)).toBe("7");
  });
});
