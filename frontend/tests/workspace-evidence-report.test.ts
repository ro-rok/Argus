import { describe, expect, it } from "vitest";
import { available, unavailable, type EvidencePresentation, type IncidentPresentationProjection } from "@/lib/investigation/projection-types";
import type { EvidenceGraphProjection } from "@/lib/investigation/evidence-graph-types";
import { buildEvidenceAnalysis, filterEvidence, formatRelativeMs, humanizeField } from "@/lib/workspace/evidence-analysis";
import { buildInvestigationReport, reportToMarkdown } from "@/lib/workspace/report";

function evidence(id: string, kind: EvidencePresentation["kind"], summary: string): EvidencePresentation {
  return {
    evidenceId: id,
    kind,
    sourceName: kind === "tool_observation" ? "search_logs" : "retrieved context",
    status: "ok",
    summary,
    detail: null,
    toolArgs: null,
    occurredAt: null,
    timestampRelativeMs: 1200,
    provenanceClass: "artifact_derived",
  };
}

const EVIDENCE = [evidence("tool:1", "tool_observation", "0 matches for timeout"), evidence("ctx:1", "retrieved_context", "runbook chunk"), evidence("tool:2", "tool_observation", "p99 latency 900ms")];

const GRAPH: EvidenceGraphProjection = {
  metadata: { incidentId: "REAL-INC-005", source: "showcase_replay", claimLevelDataAvailable: true, unavailableReason: null, sourceEventId: "evt-14" },
  claims: [
    { assertionField: "failure_mechanism", value: "Cache stampede", evidenceIds: ["tool:1", "missing:9"], uncertainty: null, sourceEventId: "evt-14", contractVersion: "causal_hypothesis_v3" },
    { assertionField: "root_cause_component", value: "product-catalog-service", evidenceIds: ["tool:2"], uncertainty: null, sourceEventId: "evt-14", contractVersion: "causal_hypothesis_v3" },
  ],
  evidence: [
    { evidenceId: "tool:1", kind: "tool_evidence", toolName: "search_logs", args: null, summary: "", detail: null, matchCount: 0, provenanceClass: "artifact_derived" },
    { evidenceId: "tool:2", kind: "tool_evidence", toolName: "query_metrics", args: null, summary: "", detail: null, matchCount: null, provenanceClass: "artifact_derived" },
  ],
  edges: [
    { claimField: "failure_mechanism", evidenceId: "tool:1", relationship: "cites", evidenceAvailable: true, evidenceUnavailableReason: null },
    { claimField: "failure_mechanism", evidenceId: "missing:9", relationship: "cites", evidenceAvailable: false, evidenceUnavailableReason: "not in appendix" },
    { claimField: "root_cause_component", evidenceId: "tool:2", relationship: "cites", evidenceAvailable: true, evidenceUnavailableReason: null },
  ],
  groundingResults: [
    {
      claimField: "failure_mechanism",
      structural: available({ rawStatus: "valid", statusValue: "supported", contractVersion: "ARGUS_CAUSAL_GROUNDING_V2" }),
      semantic: available({ status: "unsupported", reasonCodes: [], judgeReason: null, validatorProvenance: "v3", structuralValidity: true }),
    },
  ],
  safetyDecisions: [],
};

describe("evidence analysis", () => {
  it("joins citations per evidence item and reports coverage honestly", () => {
    const analysis = buildEvidenceAnalysis(EVIDENCE, available(GRAPH));
    expect(analysis.coverage).toEqual({ total: 3, toolObservations: 2, retrievedContext: 1, cited: 2, zeroMatch: 1 });
    expect(analysis.items[0].citedBy?.map((c) => c.claim.assertionField)).toEqual(["failure_mechanism"]);
    expect(analysis.items[1].citedBy).toEqual([]);
    expect(analysis.danglingCitations).toEqual([{ claimField: "failure_mechanism", evidenceId: "missing:9" }]);
  });

  it("marks citations unknown (null), never empty, when the graph has no claim-level data", () => {
    const analysis = buildEvidenceAnalysis(EVIDENCE, unavailable("Graph source artifacts are still loading."));
    expect(analysis.citationsAvailable).toBe(false);
    expect(analysis.citationsUnavailableReason).toBe("Graph source artifacts are still loading.");
    expect(analysis.items.every((item) => item.citedBy === null)).toBe(true);
    expect(analysis.coverage.cited).toBeNull();
  });

  it("filters by kind, text, and cited-only", () => {
    const { items } = buildEvidenceAnalysis(EVIDENCE, available(GRAPH));
    expect(filterEvidence(items, { kind: "tool_observation", query: "", citedOnly: false })).toHaveLength(2);
    expect(filterEvidence(items, { kind: "all", query: "runbook", citedOnly: false }).map((i) => i.evidence.evidenceId)).toEqual(["ctx:1"]);
    expect(filterEvidence(items, { kind: "all", query: "", citedOnly: true }).map((i) => i.evidence.evidenceId)).toEqual(["tool:1", "tool:2"]);
  });

  it("formats helpers", () => {
    expect(humanizeField("failure_mechanism")).toBe("Failure mechanism");
    expect(formatRelativeMs(1200)).toBe("+1.2s");
    expect(formatRelativeMs(null)).toBeNull();
  });
});

function projection(): IncidentPresentationProjection {
  return {
    source: "showcase_replay",
    incidentId: "REAL-INC-005",
    title: "REAL-INC-005: test",
    subtitle: unavailable("none"),
    narrativeSummary: available("Root cause correct, mechanism wrong."),
    lifecycleStatus: "completed",
    currentNodeName: null,
    nodes: unavailable("none"),
    evidence: EVIDENCE,
    timeline: [
      { id: "e0", sequence: 0, title: "Alert", summary: "", status: "received", actor: "pagerduty", phaseOrEventType: "alert_received", provenanceClass: "artifact_derived", occurredAt: null, timestampRelativeMs: 0, nodeName: null, evidenceIds: [], historicalUnavailableReason: null, raw: null },
    ],
    hypothesis: unavailable("none"),
    confidence: unavailable("This replay transcript did not capture a numeric confidence score."),
    approval: available({ required: true, resolved: true, decision: "escalated", reason: null, hypothesisExcerpt: null, proposedAction: null, recoveryCriteria: null }),
    actionProposal: unavailable("none"),
    recovery: available({ status: "recovered" }),
    finalState: unavailable("none"),
    capabilities: { liveUpdatesSupported: false, replaySupported: true, approvalMutationSupported: false, engineeringDetailAvailable: true },
  };
}

describe("investigation report", () => {
  it("numbers evidence once and maps claim citations onto those numbers, keeping dangling ids visible", () => {
    const report = buildInvestigationReport({ projection: projection(), graph: available(GRAPH) });
    expect(report.evidence.map((item) => item.ref)).toEqual(["E1", "E2", "E3"]);
    const mechanism = report.claims.available ? report.claims.value.find((claim) => claim.field === "failure_mechanism") : undefined;
    expect(mechanism?.refs).toEqual([
      { ref: "E1", evidenceId: "tool:1" },
      { ref: "missing:9", evidenceId: null },
    ]);
    expect(mechanism?.semantic).toMatchObject({ headline: "Unsupported" });
    const rootCause = report.claims.available ? report.claims.value.find((claim) => claim.field === "root_cause_component") : undefined;
    expect(rootCause?.semantic).toEqual({ unavailable: "No grounding result was recorded for this claim." });
  });

  it("only includes an evaluation section for replays with an accepted summary", () => {
    const withSummary = buildInvestigationReport({
      projection: projection(),
      graph: available(GRAPH),
      showcaseSummary: {
        contract_version: "c",
        schema_version: "s",
        incident_id: "REAL-INC-005",
        scenario_id: "chaos-003",
        title: "t",
        subtitle: "s",
        final_status: "completed",
        argus_incident_final_status: "escalated",
        overall_pass: false,
        dimension_matches: { root_cause_component_correct: true, failure_mechanism_correct: false },
        services: [],
        tags: [],
        source_hashes: {},
        demo_safe: true,
        known_limitations: ["Structural grounding does not prove entailment."],
      },
    });
    expect(withSummary.evaluation?.dimensions).toEqual([
      { field: "root_cause_component_correct", label: "Root cause component", correct: true },
      { field: "failure_mechanism_correct", label: "Failure mechanism", correct: false },
    ]);
    expect(withSummary.limitations).toHaveLength(1);
    expect(buildInvestigationReport({ projection: projection(), graph: available(GRAPH) }).evaluation).toBeNull();
  });

  it("exports Markdown that states the report is not independently reviewed and keeps unavailable reasons", () => {
    const markdown = reportToMarkdown(buildInvestigationReport({ projection: projection(), graph: available(GRAPH) }));
    expect(markdown).toContain("# REAL-INC-005: test");
    expect(markdown).toContain("not independently reviewed");
    expect(markdown).toContain("_Unavailable: This replay transcript did not capture a numeric confidence score._");
    expect(markdown).toContain("| Failure mechanism | Cache stampede | E1, missing:9 | Valid | Unsupported |");
    expect(markdown).toContain("**E1** `tool:1`");
  });
});
