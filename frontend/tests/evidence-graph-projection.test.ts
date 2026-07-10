import { describe, expect, it } from "vitest";
import { buildEvidenceGraphFromLiveProjection, buildEvidenceGraphFromReplay } from "@/lib/investigation/evidence-graph-projection";
import type { ReplayTranscript, ShowcaseEvidenceAppendix } from "@/lib/investigation/replay-types";
import type { RealInc005Falsification } from "@/lib/investigation/comparison-types";
import { available, unavailable, type IncidentPresentationProjection } from "@/lib/investigation/projection-types";

import realInc001ReplayJson from "../public/showcase/incidents/REAL-INC-001/replay.json";
import realInc001EvidenceJson from "../public/showcase/incidents/REAL-INC-001/evidence.json";
import realInc003ReplayJson from "../public/showcase/incidents/REAL-INC-003/replay.json";
import realInc003EvidenceJson from "../public/showcase/incidents/REAL-INC-003/evidence.json";
import realInc005ReplayJson from "../public/showcase/incidents/REAL-INC-005/replay.json";
import realInc005EvidenceJson from "../public/showcase/incidents/REAL-INC-005/evidence.json";
import realInc005FalsificationJson from "../public/showcase/semantic-grounding/real-inc-005-falsification.json";

const realInc001Replay = realInc001ReplayJson as unknown as ReplayTranscript;
const realInc001Evidence = realInc001EvidenceJson as unknown as ShowcaseEvidenceAppendix;
const realInc003Replay = realInc003ReplayJson as unknown as ReplayTranscript;
const realInc003Evidence = realInc003EvidenceJson as unknown as ShowcaseEvidenceAppendix;
const realInc005Replay = realInc005ReplayJson as unknown as ReplayTranscript;
const realInc005Evidence = realInc005EvidenceJson as unknown as ShowcaseEvidenceAppendix;
const realInc005Falsification = realInc005FalsificationJson as unknown as RealInc005Falsification;

function mustBeAvailable<T extends { available: boolean }>(result: T): asserts result is T & { available: true } {
  if (!result.available) throw new Error(`expected available, got unavailable: ${JSON.stringify(result)}`);
}

describe("buildEvidenceGraphFromReplay -- REAL-INC-005 regression (the M10.4 centerpiece)", () => {
  const result = buildEvidenceGraphFromReplay(realInc005Replay, realInc005Evidence, realInc005Falsification);
  mustBeAvailable(result);
  const graph = result.value;

  it("derives the real failure_mechanism claim value verbatim from the replay transcript", () => {
    const claim = graph.claims.find((c) => c.assertionField === "failure_mechanism");
    expect(claim?.value).toBe("Cache Layer Failure / Thundering Herd");
    expect(claim?.contractVersion).toBe("causal_hypothesis_v3");
  });

  it("draws a single 'cites' edge from failure_mechanism to the zero-match search_logs evidence", () => {
    const edges = graph.edges.filter((edge) => edge.claimField === "failure_mechanism");
    expect(edges).toHaveLength(1);
    expect(edges[0]).toMatchObject({
      evidenceId: "incident:REAL-INC-005:tool:search_logs:obs-0",
      relationship: "cites",
      evidenceAvailable: true,
    });
  });

  it("the cited evidence node reports match_count: 0, not a fabricated or omitted value", () => {
    const evidence = graph.evidence.find((e) => e.evidenceId === "incident:REAL-INC-005:tool:search_logs:obs-0");
    expect(evidence?.toolName).toBe("search_logs");
    expect(evidence?.matchCount).toBe(0);
  });

  it("V2 structural grounding resolves to 'supported' (Structurally grounded)", () => {
    const grounding = graph.groundingResults.find((g) => g.claimField === "failure_mechanism");
    mustBeAvailable(grounding!.structural);
    expect(grounding!.structural.value.statusValue).toBe("supported");
    expect(grounding!.structural.value.rawStatus).toMatch(/^valid/);
  });

  it("V3 semantic grounding resolves to 'unsupported', distinct from and not implied by V2", () => {
    const grounding = graph.groundingResults.find((g) => g.claimField === "failure_mechanism");
    mustBeAvailable(grounding!.semantic);
    expect(grounding!.semantic.value.status).toBe("unsupported");
    expect(grounding!.semantic.value.validatorProvenance).toBe("semantic_judge:gpt-5.5");
  });

  it("exposes the real semantic judge reason text when present", () => {
    const grounding = graph.groundingResults.find((g) => g.claimField === "failure_mechanism");
    mustBeAvailable(grounding!.semantic);
    expect(grounding!.semantic.value.judgeReason).toMatch(/does not establish that a cache layer failure/i);
  });

  it("the remediation safety gate's current policy evaluation blocks on this unsupported mechanism, and is explicitly not a historical decision", () => {
    const safety = graph.safetyDecisions.find((s) => s.claimField === "failure_mechanism");
    expect(safety).toBeDefined();
    expect(safety!.historicalDecision.available).toBe(false);
    if (safety!.historicalDecision.available) throw new Error("unreachable");
    expect(safety!.historicalDecision.reason).toMatch(/no historical safety-gate execution result/i);

    mustBeAvailable(safety!.policyEvaluation);
    expect(safety!.policyEvaluation.value.blocked).toBe(true);
    expect(safety!.policyEvaluation.value.reason).toMatch(/not 'supported'/);
    expect(safety!.policyEvaluation.value.reason).not.toMatch(/historical/i);
  });

  it("does not compute a safety decision for a non-gating claim field (symptom_component)", () => {
    expect(graph.claims.some((c) => c.assertionField === "symptom_component")).toBe(true);
    expect(graph.safetyDecisions.some((s) => s.claimField === "symptom_component")).toBe(false);
  });
});

describe("buildEvidenceGraphFromReplay -- structural vs semantic distinction (non-negotiable, Phase F)", () => {
  it("a structurally-valid (V2 supported) claim can still be semantically unsupported (V3) -- V2 never implies V3", () => {
    const result = buildEvidenceGraphFromReplay(realInc005Replay, realInc005Evidence, realInc005Falsification);
    mustBeAvailable(result);
    const grounding = result.value.groundingResults.find((g) => g.claimField === "failure_mechanism")!;
    mustBeAvailable(grounding.structural);
    mustBeAvailable(grounding.semantic);
    expect(grounding.structural.value.statusValue).toBe("supported");
    expect(grounding.semantic.value.status).not.toBe("supported");
  });

  it("never labels V2 and V3 with the same generic 'grounded' vocabulary", () => {
    const result = buildEvidenceGraphFromReplay(realInc005Replay, realInc005Evidence, realInc005Falsification);
    mustBeAvailable(result);
    const grounding = result.value.groundingResults.find((g) => g.claimField === "failure_mechanism")!;
    mustBeAvailable(grounding.structural);
    mustBeAvailable(grounding.semantic);
    expect(grounding.structural.value.contractVersion).toBe("ARGUS_CAUSAL_GROUNDING_V2");
    expect(grounding.semantic.value.status).toBe("unsupported");
  });
});

describe("buildEvidenceGraphFromReplay -- REAL-INC-003 (no per-incident V3 falsification artifact exists)", () => {
  it("renders claims and V2 structural grounding from the real V3-schema causal_hypothesis_v3 event", () => {
    const result = buildEvidenceGraphFromReplay(realInc003Replay, realInc003Evidence, null);
    mustBeAvailable(result);
    const claim = result.value.claims.find((c) => c.assertionField === "root_cause_component");
    expect(claim?.value).toBe("payment-service");
    const grounding = result.value.groundingResults.find((g) => g.claimField === "root_cause_component")!;
    mustBeAvailable(grounding.structural);
    expect(grounding.structural.value.statusValue).toBe("supported");
  });

  it("honestly reports semantic grounding as unavailable rather than reusing REAL-INC-005's falsification for a different incident", () => {
    // Passing REAL-INC-005's falsification report in for REAL-INC-003 must never
    // be silently applied -- the join is gated on incident_id, not just presence.
    const result = buildEvidenceGraphFromReplay(realInc003Replay, realInc003Evidence, realInc005Falsification);
    mustBeAvailable(result);
    for (const grounding of result.value.groundingResults) {
      expect(grounding.semantic.available).toBe(false);
      if (grounding.semantic.available) throw new Error("unreachable");
      expect(grounding.semantic.reason).toMatch(/not captured/i);
    }
  });
});

describe("buildEvidenceGraphFromReplay -- REAL-INC-001 (V2-only, no causal_hypothesis_v3 event; evaluator-verdict events excluded)", () => {
  const result = buildEvidenceGraphFromReplay(realInc001Replay, realInc001Evidence, null);
  mustBeAvailable(result);

  it("falls back to the V2 schema's own field names (affected_component), never the V3-only symptom_component/root_cause_component", () => {
    expect(result.value.claims.some((c) => c.assertionField === "affected_component")).toBe(true);
    expect(result.value.claims.some((c) => c.assertionField === "symptom_component")).toBe(false);
    expect(result.value.claims.some((c) => c.assertionField === "root_cause_component")).toBe(false);
  });

  it("never mistakes the evaluator-verdict event (dimension-match booleans, same phase) for a claim", () => {
    // REAL-INC-001's causal_hypothesis_v2 phase has two events: the real
    // agent-authored claim (evt-11) and an evaluator scoring event (evt-12)
    // whose causal_fields hold booleans like affected_component_match, not
    // {value, evidence_ids} assertions. The builder must only ever pick the
    // former.
    expect(result.value.claims.every((c) => typeof c.value === "string")).toBe(true);
    expect(result.value.claims.some((c) => c.assertionField.endsWith("_match"))).toBe(false);
    expect(result.value.metadata.sourceEventId).toBe("evt-11");
  });

  it("has no safety decisions since REAL-INC-001 has no root_cause_component/failure_mechanism V3 gating fields", () => {
    // failure_mechanism IS a V2 field too, so it IS gating-eligible; only
    // root_cause_component (V3-only) is absent.
    expect(result.value.safetyDecisions.some((s) => s.claimField === "root_cause_component")).toBe(false);
  });
});

describe("buildEvidenceGraphFromReplay -- missing/mismatched data fails honestly (fail closed)", () => {
  it("no V3 falsification report at all -> semantic unavailable, never fabricated", () => {
    const result = buildEvidenceGraphFromReplay(realInc005Replay, realInc005Evidence, null);
    mustBeAvailable(result);
    for (const grounding of result.value.groundingResults) {
      expect(grounding.semantic.available).toBe(false);
    }
  });

  it("a falsification report whose asserted failure_mechanism text disagrees with the replay's own claim fails the WHOLE incident's semantic grounding closed, not just one field", () => {
    const mismatched: RealInc005Falsification = {
      ...realInc005Falsification,
      failure_mechanism: { ...realInc005Falsification.failure_mechanism, asserted_value: "A completely different claim text" },
    };
    const result = buildEvidenceGraphFromReplay(realInc005Replay, realInc005Evidence, mismatched);
    mustBeAvailable(result);
    for (const grounding of result.value.groundingResults) {
      expect(grounding.semantic.available).toBe(false);
      if (grounding.semantic.available) throw new Error("unreachable");
      expect(grounding.semantic.reason).toMatch(/does not match|refusing to combine/i);
    }
  });

  it("a claim citing an evidence_id absent from the evidence appendix reports the edge as unavailable rather than fabricating a node", () => {
    const evidenceMissingCitation: ShowcaseEvidenceAppendix = {
      ...realInc005Evidence,
      entries: realInc005Evidence.entries.filter((entry) => entry.evidence_id !== "incident:REAL-INC-005:tool:search_logs:obs-0"),
    };
    const result = buildEvidenceGraphFromReplay(realInc005Replay, evidenceMissingCitation, realInc005Falsification);
    mustBeAvailable(result);
    const edge = result.value.edges.find((e) => e.claimField === "failure_mechanism");
    expect(edge?.evidenceAvailable).toBe(false);
    expect(edge?.evidenceUnavailableReason).toMatch(/not found/i);
    expect(result.value.evidence.some((e) => e.evidenceId === "incident:REAL-INC-005:tool:search_logs:obs-0")).toBe(false);
  });

  it("an unrecognized grounding_status encoding on the claim event fails safe to unavailable structural grounding, never a positive default", () => {
    const mutated: ReplayTranscript = {
      ...realInc005Replay,
      timeline_events: realInc005Replay.timeline_events.map((event) => (event.event_id === "evt-16" ? { ...event, grounding_status: "some unrecognized encoding" } : event)),
    };
    const result = buildEvidenceGraphFromReplay(mutated, realInc005Evidence, realInc005Falsification);
    mustBeAvailable(result);
    const grounding = result.value.groundingResults.find((g) => g.claimField === "failure_mechanism")!;
    mustBeAvailable(grounding.structural);
    expect(grounding.structural.value.statusValue).toBe("unavailable");
  });

  it("a transcript with no causal hypothesis events at all reports the whole graph unavailable", () => {
    const empty: ReplayTranscript = { ...realInc005Replay, timeline_events: [] };
    const result = buildEvidenceGraphFromReplay(empty, realInc005Evidence, null);
    expect(result.available).toBe(false);
    if (result.available) throw new Error("unreachable");
    expect(result.reason).toMatch(/no claim-level causal hypothesis/i);
  });
});

function buildLiveProjectionFixture(overrides: Partial<IncidentPresentationProjection> = {}): IncidentPresentationProjection {
  return {
    source: "live",
    incidentId: "LIVE-INC-1",
    title: "Live investigation",
    subtitle: unavailable("not captured"),
    narrativeSummary: unavailable("not captured"),
    lifecycleStatus: "running",
    currentNodeName: "hypothesis_generator",
    nodes: unavailable("not captured"),
    evidence: [],
    timeline: [],
    hypothesis: unavailable("This live investigation has not reached hypothesis generation yet."),
    confidence: unavailable("not captured"),
    approval: unavailable("not captured"),
    actionProposal: unavailable("not captured"),
    recovery: unavailable("not captured"),
    finalState: unavailable("not captured"),
    capabilities: { liveUpdatesSupported: true, replaySupported: false, approvalMutationSupported: true, engineeringDetailAvailable: true },
    ...overrides,
  };
}

describe("buildEvidenceGraphFromLiveProjection -- honest partial state (live events carry no per-claim evidence citations)", () => {
  it("reports unavailable before hypothesis generation has run", () => {
    const projection = buildLiveProjectionFixture();
    const result = buildEvidenceGraphFromLiveProjection(projection);
    expect(result.available).toBe(false);
    if (result.available) throw new Error("unreachable");
    expect(result.reason).toMatch(/has not reached hypothesis generation/i);
  });

  it("once a hypothesis exists, returns an honest degraded state: no fabricated claims/edges, claimLevelDataAvailable is false", () => {
    const projection = buildLiveProjectionFixture({
      hypothesis: available({ excerpt: "some hypothesis text", structuredCausalStatus: "ok", structuredCausalStatusV3: null }),
    });
    const result = buildEvidenceGraphFromLiveProjection(projection);
    mustBeAvailable(result);
    expect(result.value.metadata.claimLevelDataAvailable).toBe(false);
    expect(result.value.metadata.unavailableReason).toMatch(/not available for live investigations/i);
    expect(result.value.claims).toHaveLength(0);
    expect(result.value.edges).toHaveLength(0);
  });
});
