import { describe, expect, it } from "vitest";
import { projectFromEvents, projectLiveWindow, sortAndDedupeEvents } from "@/lib/investigation/event-reducer";
import type { InvestigationEvent } from "@/lib/investigation/event-types";

function makeEvent(overrides: Partial<InvestigationEvent> & Pick<InvestigationEvent, "sequence" | "event_type">): InvestigationEvent {
  return {
    schema_version: "ARGUS_INVESTIGATION_EVENT_V1",
    event_id: `incident:inc-test:event:${overrides.sequence}`,
    incident_id: "inc-test",
    occurred_at: `2026-07-10T00:00:${String(overrides.sequence).padStart(2, "0")}Z`,
    producer: "graph",
    node_name: null,
    payload: {},
    ...overrides,
  };
}

const SAMPLE_EVENTS: InvestigationEvent[] = [
  makeEvent({ sequence: 1, event_type: "investigation.started", producer: "worker", payload: { service: "checkout-service" } }),
  makeEvent({ sequence: 2, event_type: "node.started", node_name: "triage" }),
  makeEvent({ sequence: 3, event_type: "node.completed", node_name: "triage", payload: { severity: "P2" } }),
  makeEvent({ sequence: 4, event_type: "node.started", node_name: "retrieve_context" }),
  makeEvent({
    sequence: 5,
    event_type: "evidence.recorded",
    node_name: "retrieve_context",
    producer: "tool-runtime",
    payload: { evidence_id: "retrieval:doc-1", evidence_kind: "retrieval", source_name: "Runbook", status: "ok", safe_summary: "Runbook chunk retrieved." },
  }),
  makeEvent({ sequence: 6, event_type: "node.completed", node_name: "retrieve_context", payload: { retrieved_count: 1 } }),
  makeEvent({ sequence: 7, event_type: "node.started", node_name: "gather_evidence", payload: { round: 1 } }),
  makeEvent({
    sequence: 8,
    event_type: "tool.call.completed",
    node_name: "gather_evidence",
    producer: "tool-runtime",
    payload: { tool_name: "query_metrics", evidence_id: "incident:inc-test:tool:query_metrics:obs-0", safe_arguments: { service: "checkout-service" }, bounded_result_projection: { error_rate: 0.23 } },
  }),
  makeEvent({
    sequence: 9,
    event_type: "evidence.recorded",
    node_name: "gather_evidence",
    producer: "tool-runtime",
    payload: { evidence_id: "incident:inc-test:tool:query_metrics:obs-0", evidence_kind: "tool", source_name: "query_metrics", status: "ok", safe_summary: "High error rate." },
  }),
  makeEvent({ sequence: 10, event_type: "node.completed", node_name: "gather_evidence", payload: { round: 1, new_evidence_count: 1 } }),
  makeEvent({
    sequence: 11,
    event_type: "node.completed",
    node_name: "hypothesis_generator",
    payload: { hypothesis_excerpt: "payment-service is degraded", structured_causal_status: "valid" },
  }),
  makeEvent({ sequence: 12, event_type: "node.completed", node_name: "confidence_scorer", payload: { confidence: 0.72 } }),
  makeEvent({
    sequence: 13,
    event_type: "approval.required",
    producer: "worker",
    payload: { hypothesis_excerpt: "payment-service is degraded", confidence: 0.72, proposed_action: { type: "restart_pod" }, recovery_criteria: {} },
  }),
];

describe("projectFromEvents determinism and idempotency", () => {
  it("produces a deep-equal result across repeated calls with the same input", () => {
    const first = projectFromEvents(SAMPLE_EVENTS);
    const second = projectFromEvents(SAMPLE_EVENTS);
    expect(first).toEqual(second);
  });

  it("is insensitive to input ordering (sorts by sequence internally)", () => {
    const shuffled = [...SAMPLE_EVENTS].reverse();
    expect(projectFromEvents(shuffled)).toEqual(projectFromEvents(SAMPLE_EVENTS));
  });

  it("deduplicates repeated events by event_id (at-least-once delivery safety)", () => {
    const withDuplicates = [...SAMPLE_EVENTS, SAMPLE_EVENTS[0], SAMPLE_EVENTS[3]];
    expect(projectFromEvents(withDuplicates)).toEqual(projectFromEvents(SAMPLE_EVENTS));
  });
});

describe("projectFromEvents node lifecycle reconstruction", () => {
  it("marks untouched nodes as pending, never fabricating a status", () => {
    const projection = projectFromEvents(SAMPLE_EVENTS);
    expect(projection.nodes.available).toBe(true);
    if (!projection.nodes.available) throw new Error("unreachable");
    const executeReport = projection.nodes.value.find((node) => node.name === "execute_report");
    expect(executeReport?.status).toBe("pending");
    expect(executeReport?.startCount).toBe(0);
  });

  it("marks a completed node as completed with its bounded summary", () => {
    const projection = projectFromEvents(SAMPLE_EVENTS);
    if (!projection.nodes.available) throw new Error("unreachable");
    const triage = projection.nodes.value.find((node) => node.name === "triage");
    expect(triage?.status).toBe("completed");
    expect(triage?.lastSummary).toEqual({ severity: "P2" });
  });

  it("tracks currentNodeName as the node most recently started without a matching completion", () => {
    const projection = projectFromEvents(SAMPLE_EVENTS);
    // gather_evidence started (seq 7) and completed (seq 10); no node started after that.
    expect(projection.currentNodeName).toBeNull();
  });

  it("reports currentNodeName while a node is mid-execution", () => {
    const midExecution = SAMPLE_EVENTS.slice(0, 7); // up through node.started gather_evidence
    const projection = projectFromEvents(midExecution);
    expect(projection.currentNodeName).toBe("gather_evidence");
  });

  it("marks a node as failed with its safe failure reason, never a raw exception", () => {
    const failed = [...SAMPLE_EVENTS.slice(0, 2), makeEvent({ sequence: 3, event_type: "node.failed", node_name: "triage", payload: { safe_failure_reason: "ValueError: bad input" } })];
    const projection = projectFromEvents(failed);
    if (!projection.nodes.available) throw new Error("unreachable");
    const triage = projection.nodes.value.find((node) => node.name === "triage");
    expect(triage?.status).toBe("failed");
    expect(triage?.failureReason).toBe("ValueError: bad input");
  });

  it("counts a re-run node's start count across the evidence-gathering loop", () => {
    const looped = [
      ...SAMPLE_EVENTS,
      makeEvent({ sequence: 14, event_type: "node.started", node_name: "gather_evidence", payload: { round: 2 } }),
      makeEvent({ sequence: 15, event_type: "node.completed", node_name: "gather_evidence", payload: { round: 2 } }),
    ];
    const projection = projectFromEvents(looped);
    if (!projection.nodes.available) throw new Error("unreachable");
    expect(projection.nodes.value.find((node) => node.name === "gather_evidence")?.startCount).toBe(2);
  });
});

describe("projectFromEvents lifecycle status", () => {
  it("reports unknown with zero events and no snapshot", () => {
    expect(projectFromEvents([]).lifecycleStatus).toBe("unknown");
  });

  it("reports starting once investigation.started fires with no node events yet", () => {
    expect(projectFromEvents([SAMPLE_EVENTS[0]]).lifecycleStatus).toBe("starting");
  });

  it("reports running once node execution begins", () => {
    expect(projectFromEvents(SAMPLE_EVENTS.slice(0, 3)).lifecycleStatus).toBe("running");
  });

  it("reports completed once investigation.completed fires", () => {
    const completed = [...SAMPLE_EVENTS, makeEvent({ sequence: 14, event_type: "investigation.completed", producer: "worker", payload: { final_status: "completed" } })];
    expect(projectFromEvents(completed).lifecycleStatus).toBe("completed");
  });

  it("reports escalated (not completed or failed) for a real escalation terminal event", () => {
    const escalated = [...SAMPLE_EVENTS, makeEvent({ sequence: 14, event_type: "investigation.escalated", producer: "worker", payload: { reason: "confidence too low" } })];
    expect(projectFromEvents(escalated).lifecycleStatus).toBe("escalated");
  });

  it("reports failed once investigation.failed fires", () => {
    const failed = [...SAMPLE_EVENTS, makeEvent({ sequence: 14, event_type: "investigation.failed", producer: "worker", payload: { safe_failure_reason: "investigation_failed" } })];
    expect(projectFromEvents(failed).lifecycleStatus).toBe("failed");
  });
});

describe("projectFromEvents evidence/approval/confidence honesty", () => {
  it("never claims confidence is available before a confidence_scorer node.completed event exists", () => {
    const projection = projectFromEvents(SAMPLE_EVENTS.slice(0, 10));
    expect(projection.confidence.available).toBe(false);
  });

  it("exposes confidence once confidence_scorer completes", () => {
    const projection = projectFromEvents(SAMPLE_EVENTS);
    expect(projection.confidence).toEqual({ available: true, value: { value: 0.72, components: null } });
  });

  it("builds evidence entries only from evidence.recorded events, mapping retrieval/tool kinds correctly", () => {
    const projection = projectFromEvents(SAMPLE_EVENTS);
    expect(projection.evidence).toHaveLength(2);
    expect(projection.evidence[0].kind).toBe("retrieved_context");
    expect(projection.evidence[0].status).toBe("retrieved");
    expect(projection.evidence[1].kind).toBe("tool_observation");
    expect(projection.evidence[1].status).toBe("observed");
    expect(projection.evidence[1].toolArgs).toEqual({ service: "checkout-service" });
  });

  it("never fabricates a human-approval-reason text the backend does not persist", () => {
    const resolved = [...SAMPLE_EVENTS, makeEvent({ sequence: 14, event_type: "approval.resolved", producer: "api", payload: { decision: "approved", has_reason: true } })];
    const projection = projectFromEvents(resolved);
    expect(projection.approval.available).toBe(true);
    if (!projection.approval.available) throw new Error("unreachable");
    expect(projection.approval.value.resolved).toBe(true);
    expect(projection.approval.value.decision).toBe("approved");
    // has_reason=true does NOT mean we can show reason text -- it is never emitted.
    expect(projection.approval.value.reason).toBeNull();
  });

  it("reports approval unavailable before any approval.required event", () => {
    const projection = projectFromEvents(SAMPLE_EVENTS.slice(0, 10));
    expect(projection.approval.available).toBe(false);
  });
});

describe("projectLiveWindow scrub-cursor reconstruction", () => {
  it("reconstructing at the final index equals the full unwindowed projection (minus snapshot enrichment)", () => {
    const full = projectFromEvents(SAMPLE_EVENTS);
    const windowed = projectLiveWindow(SAMPLE_EVENTS, SAMPLE_EVENTS.length - 1);
    expect(windowed).toEqual(full);
  });

  it("a past cursor never reflects events that have not happened yet", () => {
    const windowed = projectLiveWindow(SAMPLE_EVENTS, 1); // through node.started triage only
    expect(windowed.currentNodeName).toBe("triage");
    expect(windowed.confidence.available).toBe(false);
    expect(windowed.approval.available).toBe(false);
  });

  it("is deterministic: repeated calls at the same cursor produce a deep-equal result", () => {
    const a = projectLiveWindow(SAMPLE_EVENTS, 5);
    const b = projectLiveWindow(SAMPLE_EVENTS, 5);
    expect(a).toEqual(b);
  });
});

describe("sortAndDedupeEvents", () => {
  it("sorts strictly by sequence and removes duplicate event_ids", () => {
    const result = sortAndDedupeEvents([SAMPLE_EVENTS[2], SAMPLE_EVENTS[0], SAMPLE_EVENTS[0], SAMPLE_EVENTS[1]]);
    expect(result.map((e) => e.sequence)).toEqual([1, 2, 3]);
  });

  it("dedups strictly by event_id, never by sequence -- two distinct event_ids sharing a sequence are both retained", () => {
    const eventA = { ...SAMPLE_EVENTS[0], event_id: "incident:inc-test:event:1-a" };
    const eventB = { ...SAMPLE_EVENTS[0], event_id: "incident:inc-test:event:1-b" };
    const result = sortAndDedupeEvents([eventA, eventB]);
    expect(result).toHaveLength(2);
    expect(result.map((e) => e.event_id).sort()).toEqual(["incident:inc-test:event:1-a", "incident:inc-test:event:1-b"]);
  });

  it("resolves out-of-order arrival (3, 1, 2) to ascending sequence order (1, 2, 3)", () => {
    const result = sortAndDedupeEvents([SAMPLE_EVENTS[2], SAMPLE_EVENTS[0], SAMPLE_EVENTS[1]]);
    expect(result.map((e) => e.sequence)).toEqual([1, 2, 3]);
  });

  it("preserves a valid sequence gap (1, 3, 4) without synthesizing the missing 2", () => {
    const one = makeEvent({ sequence: 1, event_type: "node.started", node_name: "triage" });
    const three = makeEvent({ sequence: 3, event_type: "node.completed", node_name: "triage" });
    const four = makeEvent({ sequence: 4, event_type: "node.started", node_name: "retrieve_context" });
    const result = sortAndDedupeEvents([three, one, four]);
    expect(result.map((e) => e.sequence)).toEqual([1, 3, 4]);
  });
});
