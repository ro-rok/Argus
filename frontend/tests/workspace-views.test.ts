import { describe, expect, it } from "vitest";
import type { IncidentRecordDTO } from "@/lib/investigation/incident-types";
import type { IncidentCorpusEntry } from "@/lib/incidents/corpus";
import type { TimelineEntryPresentation } from "@/lib/investigation/projection-types";
import { available, unavailable } from "@/lib/investigation/projection-types";
import { liveIncidentToEntry } from "@/lib/workspace/investigation-index";
import {
  buildApprovalQueues,
  buildCompareRows,
  buildForensicView,
  buildServiceDirectory,
  filterTimeline,
  objectRows,
  timelineFacets,
} from "@/lib/workspace/workspace-views";

function incident(id: string, status: string, updated: string, approval = ""): IncidentRecordDTO {
  return {
    incident_id: id,
    alert_text: "alert",
    service: "checkout-service",
    symptoms: [],
    thread_id: "t",
    status,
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
    approval_decision: approval,
    execution_result: {},
    recovery_check_result: {},
    resolution_status: "",
    trust_level: "",
    postmortem: "",
    kb_doc_id: "",
    state: {},
    interrupt: null,
    created_at: updated,
    updated_at: updated,
  };
}

function corpusEntry(id: string, overrides: Partial<IncidentCorpusEntry> = {}): IncidentCorpusEntry {
  return {
    incidentId: id,
    title: `${id}: t`,
    subtitle: "s",
    services: ["checkout-service", "payment-service"],
    scenarioId: "chaos-001",
    tags: [],
    knownLimitations: [],
    argusFinalStatus: "completed",
    overallPass: true,
    faultClass: available({ id: "hard_dependency_outage", label: "Hard dependency outage" }),
    rootCauseComponent: available("payment-service"),
    symptomComponent: available("checkout-service"),
    failureMechanism: available("connection refused"),
    structuralGroundingResult: available(true),
    semanticGroundingStatus: unavailable("none"),
    zeroMatchEvidenceCited: unavailable("none"),
    productionModel: available("m"),
    investigationGeneration: unavailable("none"),
    sourceAuthority: [],
    theaterHref: `/incidents/${id}`,
    ...overrides,
  };
}

describe("approval queues", () => {
  it("puts the longest-waiting decision first and lists only recorded decisions as decided", () => {
    const queues = buildApprovalQueues([
      incident("NEW", "pending_approval", "2026-11-23T10:00:00Z"),
      incident("OLD", "pending_approval", "2026-11-23T08:00:00Z"),
      incident("DONE", "completed", "2026-11-23T09:00:00Z", "approved"),
      incident("NODECISION", "completed", "2026-11-23T09:30:00Z"),
    ]);
    expect(queues.pending.map((item) => item.incident_id)).toEqual(["OLD", "NEW"]);
    expect(queues.decided.map((item) => item.incident_id)).toEqual(["DONE"]);
  });

  it("stringifies nested action fields instead of dropping them", () => {
    expect(objectRows({ type: "rollback_deploy", target: { name: "x" }, note: null })).toEqual([
      { key: "type", label: "Type", value: "rollback_deploy" },
      { key: "target", label: "Target", value: '{"name":"x"}' },
      { key: "note", label: "Note", value: "null" },
    ]);
  });
});

describe("service directory", () => {
  it("includes services that only appear as an ARGUS-asserted root cause and counts roles per replay", () => {
    const live = [liveIncidentToEntry({ ...incident("L1", "pending_approval", "2026-11-23T10:00:00Z"), service: "cart-service" })];
    const services = buildServiceDirectory(live, [corpusEntry("REAL-INC-001"), corpusEntry("REAL-INC-002", { services: ["checkout-service"] })]);
    const payment = services.find((service) => service.name === "payment-service");
    expect(payment?.rootCauseClaims).toEqual(["REAL-INC-001", "REAL-INC-002"]);
    const cart = services.find((service) => service.name === "cart-service");
    expect(cart).toMatchObject({ liveCount: 1, awaitingApprovalCount: 1, replayCount: 0 });
    expect(services.find((service) => service.name === "checkout-service")?.symptomClaims).toEqual(["REAL-INC-001", "REAL-INC-002"]);
  });
});

describe("compare rows", () => {
  it("flags differing rows and reads evaluation dimensions from both summaries", () => {
    const a = { entry: corpusEntry("A"), summary: undefined, scenario: undefined };
    const b = {
      entry: corpusEntry("B", { overallPass: false, failureMechanism: available("cache stampede") }),
      summary: { dimension_matches: { failure_mechanism_correct: false } } as never,
      scenario: undefined,
    };
    const rows = buildCompareRows(a, b);
    expect(rows.find((row) => row.label === "Root cause component")?.differs).toBe(false);
    expect(rows.find((row) => row.label === "Failure mechanism")?.differs).toBe(true);
    expect(rows.find((row) => row.label === "Overall")).toMatchObject({ a: "Pass", b: "Fail", tone: { a: "good", b: "bad" } });
    // A missing summary is "not recorded", never "incorrect".
    expect(rows.find((row) => row.group === "Evaluation" && row.label === "Failure mechanism")).toMatchObject({ a: null, b: "Incorrect" });
    expect(rows.find((row) => row.label === "Tool result events")).toMatchObject({ a: null, b: null, differs: false });
  });
});

describe("timeline ledger", () => {
  const entry = (sequence: number, actor: string, phase: string, evidenceIds: string[] = []): TimelineEntryPresentation => ({
    id: `e${sequence}`,
    sequence,
    title: `title ${sequence}`,
    summary: phase === "tool_call" ? "search_logs zero matches" : "",
    status: "completed",
    actor,
    phaseOrEventType: phase,
    provenanceClass: "artifact_derived",
    occurredAt: null,
    timestampRelativeMs: null,
    nodeName: null,
    evidenceIds,
    historicalUnavailableReason: null,
    raw: null,
  });
  const entries = [entry(0, "pagerduty", "alert_received"), entry(1, "argus", "tool_call", ["tool:1"]), entry(2, "argus", "hypothesis")];

  it("counts facets and filters by actor, phase, text and evidence", () => {
    expect(timelineFacets(entries).actors).toEqual([
      { value: "pagerduty", count: 1 },
      { value: "argus", count: 2 },
    ]);
    expect(filterTimeline(entries, { actor: "argus", phase: "", query: "", withEvidenceOnly: false })).toHaveLength(2);
    expect(filterTimeline(entries, { actor: "", phase: "", query: "zero matches", withEvidenceOnly: false }).map((e) => e.sequence)).toEqual([1]);
    expect(filterTimeline(entries, { actor: "", phase: "", query: "", withEvidenceOnly: true }).map((e) => e.sequence)).toEqual([1]);
  });
});

describe("forensic view", () => {
  it("keeps answers verbatim, separates notes and provenance, and keeps every other finding", () => {
    const view = buildForensicView({
      contract_version: "c",
      demo_safe: true,
      schema_version: "s",
      forensic_run_id: "run-1",
      incident_id: "REAL-INC-005",
      source_path: "evaluations/x.json",
      source_sha256: "abc",
      findings: {
        answers: { rag_primed_incorrect_mechanism: true, v3_overall_pass: false },
        answers_confidence: { rag_primed_incorrect_mechanism: "high" },
        notes: ["Artifact-only analysis."],
        scenario_id: "chaos-003",
        deploy_evidence_count: 1,
      },
    });
    expect(view.answers).toEqual([
      { key: "rag_primed_incorrect_mechanism", question: "Rag primed incorrect mechanism", answer: true, confidence: "high" },
      { key: "v3_overall_pass", question: "V3 overall pass", answer: false, confidence: null },
    ]);
    expect(view.notes).toEqual(["Artifact-only analysis."]);
    expect(view.provenance.map((row) => row.label)).toEqual(["Forensic run", "Scenario", "Source", "Source SHA-256"]);
    expect(view.additional).toEqual([{ key: "deploy_evidence_count", label: "Deploy evidence count", value: 1 }]);
  });
});
