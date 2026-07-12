import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { useInvestigationEventStream } from "@/lib/hooks/use-investigation-event-stream";
import { projectFromEvents } from "@/lib/investigation/event-reducer";
import { buildEvent, FakeEventSource, installFakeEventSource } from "./fixtures/fake-event-source";

/**
 * Integration coverage for the full live pipeline described by the M10.2
 * SSE-correction pass:
 *
 *   named SSE event -> LiveSSEAdapter -> useInvestigationEventStream ->
 *   event list -> projectFromEvents -> presentation state
 *
 * These tests dispatch through the SAME named-event mechanism a real
 * browser uses (`FakeEventSource.emitNamedEvent`), never by calling the
 * hook's internals directly -- this is what actually proves the fix,
 * since the pre-fix adapter would silently receive nothing here too.
 */
describe("useInvestigationEventStream integration", () => {
  let restore: () => void;

  beforeEach(() => {
    restore = installFakeEventSource().restore;
  });

  afterEach(() => {
    restore();
  });

  it("Phase H: a real named-event sequence flows through to the deterministic reducer's presentation state", () => {
    const { result } = renderHook(() => useInvestigationEventStream("inc-1", true));
    const source = FakeEventSource.instances[0];

    const started = buildEvent({ event_type: "investigation.started", sequence: 1, node_name: null, producer: "worker" });
    const nodeStarted = buildEvent({ event_type: "node.started", sequence: 2, node_name: "gather_evidence" });
    const evidenceRecorded = buildEvent({
      event_type: "evidence.recorded",
      sequence: 3,
      node_name: "gather_evidence",
      producer: "tool-runtime",
      payload: { evidence_id: "incident:inc-1:tool:query_metrics:obs-0", evidence_kind: "tool", source_name: "query_metrics", status: "ok", safe_summary: "High error rate." },
    });
    const nodeCompleted = buildEvent({ event_type: "node.completed", sequence: 4, node_name: "gather_evidence", payload: { round: 1 } });

    act(() => {
      source.emitNamedEvent(started.event_type, started);
      source.emitNamedEvent(nodeStarted.event_type, nodeStarted);
      source.emitNamedEvent(evidenceRecorded.event_type, evidenceRecorded);
      source.emitNamedEvent(nodeCompleted.event_type, nodeCompleted);
    });

    expect(result.current.events).toHaveLength(4);

    const projection = projectFromEvents(result.current.events);
    expect(projection.lifecycleStatus).toBe("running");
    expect(projection.timeline).toHaveLength(4);
    expect(projection.evidence).toHaveLength(1);
    expect(projection.nodes.available).toBe(true);
    if (!projection.nodes.available) throw new Error("unreachable");
    const gatherEvidence = projection.nodes.value.find((node) => node.name === "gather_evidence");
    expect(gatherEvidence?.status).toBe("completed");
  });

  it("Phase F: the same event_id delivered twice (at-least-once redelivery) is deduplicated to one entry", () => {
    const { result } = renderHook(() => useInvestigationEventStream("inc-1", true));
    const source = FakeEventSource.instances[0];
    const event = buildEvent({ event_type: "node.completed", sequence: 5, node_name: "triage" });

    act(() => {
      source.emitNamedEvent(event.event_type, event);
      source.emitNamedEvent(event.event_type, event); // reconnect redelivery of the same durable event
    });

    expect(result.current.events).toHaveLength(1);
    expect(result.current.events[0]).toEqual(event);
  });

  it("Phase F: two distinct event_ids that happen to share a sequence are both retained (dedup key is event_id, not sequence)", () => {
    const { result } = renderHook(() => useInvestigationEventStream("inc-1", true));
    const source = FakeEventSource.instances[0];
    const eventA = { ...buildEvent({ event_type: "node.completed", sequence: 9, node_name: "triage" }), event_id: "incident:inc-1:event:9-a" };
    const eventB = { ...buildEvent({ event_type: "node.failed", sequence: 9, node_name: "triage" }), event_id: "incident:inc-1:event:9-b" };

    act(() => {
      source.emitNamedEvent(eventA.event_type, eventA);
      source.emitNamedEvent(eventB.event_type, eventB);
    });

    expect(result.current.events).toHaveLength(2);
    expect(result.current.events.map((e) => e.event_id).sort()).toEqual(["incident:inc-1:event:9-a", "incident:inc-1:event:9-b"]);
  });

  it("Phase G: events arriving out of order are presented sorted by sequence", () => {
    const { result } = renderHook(() => useInvestigationEventStream("inc-1", true));
    const source = FakeEventSource.instances[0];
    const first = buildEvent({ event_type: "node.started", sequence: 1, node_name: "triage" });
    const second = buildEvent({ event_type: "node.completed", sequence: 2, node_name: "triage" });
    const third = buildEvent({ event_type: "node.started", sequence: 3, node_name: "retrieve_context" });

    act(() => {
      // Arrival order 3, 1, 2 -- e.g. a reconnect racing a live tail delivery.
      source.emitNamedEvent(third.event_type, third);
      source.emitNamedEvent(first.event_type, first);
      source.emitNamedEvent(second.event_type, second);
    });

    expect(result.current.events.map((e) => e.sequence)).toEqual([1, 2, 3]);
  });

  it("Phase G: a valid sequence gap (1, 3, 4) is preserved, never synthesizing the missing 2", () => {
    const { result } = renderHook(() => useInvestigationEventStream("inc-1", true));
    const source = FakeEventSource.instances[0];
    const one = buildEvent({ event_type: "node.started", sequence: 1, node_name: "triage" });
    const three = buildEvent({ event_type: "node.completed", sequence: 3, node_name: "triage" });
    const four = buildEvent({ event_type: "node.started", sequence: 4, node_name: "retrieve_context" });

    act(() => {
      source.emitNamedEvent(one.event_type, one);
      source.emitNamedEvent(three.event_type, three);
      source.emitNamedEvent(four.event_type, four);
    });

    expect(result.current.events.map((e) => e.sequence)).toEqual([1, 3, 4]);
  });

  it("reports 'unavailable' and opens no connection when disabled", () => {
    const { result } = renderHook(() => useInvestigationEventStream("inc-1", false));
    expect(result.current.connectionState).toBe("unavailable");
    expect(FakeEventSource.instances).toHaveLength(0);
  });

  it("closes the stream once a terminal event arrives, instead of letting the browser reconnect forever against a closed incident", () => {
    const { result } = renderHook(() => useInvestigationEventStream("inc-1", true));
    const source = FakeEventSource.instances[0];
    const completed = buildEvent({ event_type: "investigation.completed", sequence: 6, node_name: null, payload: { final_status: "completed" } });

    act(() => {
      source.emitNamedEvent(completed.event_type, completed);
    });

    expect(source.readyState).toBe(FakeEventSource.CLOSED);
    expect(result.current.connectionState).toBe("closed");
  });

  it("closes the stream on investigation.failed and investigation.escalated too", () => {
    const failed = buildEvent({ event_type: "investigation.failed", sequence: 1, node_name: null, payload: { safe_failure_reason: "investigation_failed" } });
    const { result: failedResult } = renderHook(() => useInvestigationEventStream("inc-failed", true));
    act(() => {
      FakeEventSource.instances[0].emitNamedEvent(failed.event_type, failed);
    });
    expect(FakeEventSource.instances[0].readyState).toBe(FakeEventSource.CLOSED);
    expect(failedResult.current.connectionState).toBe("closed");

    const escalated = buildEvent({ event_type: "investigation.escalated", sequence: 1, node_name: null, payload: { reason: "Confidence too low." } });
    renderHook(() => useInvestigationEventStream("inc-escalated", true));
    act(() => {
      FakeEventSource.instances[1].emitNamedEvent(escalated.event_type, escalated);
    });
    expect(FakeEventSource.instances[1].readyState).toBe(FakeEventSource.CLOSED);
  });

  it("closes the stream and stops accepting events on unmount", () => {
    const { unmount } = renderHook(() => useInvestigationEventStream("inc-1", true));
    const source = FakeEventSource.instances[0];
    unmount();
    expect(source.readyState).toBe(FakeEventSource.CLOSED);
  });

  it("a duplicate terminal event (same event_id redelivered) does not double-close or re-append", () => {
    const { result } = renderHook(() => useInvestigationEventStream("inc-1", true));
    const source = FakeEventSource.instances[0];
    const completed = buildEvent({ event_type: "investigation.completed", sequence: 6, node_name: null, payload: { final_status: "completed" } });

    act(() => {
      source.emitNamedEvent(completed.event_type, completed);
      // Redelivery of the exact same durable event (real at-least-once
      // reconnect behavior); the hook's own event_id dedup must drop it
      // before the terminal-close logic ever re-runs against it.
      source.emitNamedEvent(completed.event_type, completed);
    });

    expect(result.current.events).toHaveLength(1);
    expect(source.readyState).toBe(FakeEventSource.CLOSED);
    expect(result.current.connectionState).toBe("closed");
  });

  it("ignores a stale event delivered after the stream has already closed", () => {
    const { result } = renderHook(() => useInvestigationEventStream("inc-1", true));
    const source = FakeEventSource.instances[0];
    const completed = buildEvent({ event_type: "investigation.completed", sequence: 6, node_name: null, payload: { final_status: "completed" } });
    const stale = buildEvent({ event_type: "node.completed", sequence: 7, node_name: "triage" });

    act(() => {
      source.emitNamedEvent(completed.event_type, completed);
    });
    expect(source.readyState).toBe(FakeEventSource.CLOSED);

    act(() => {
      // The listeners were removed by close(); a frame arriving on this
      // (already-closed, from a real EventSource's perspective) connection
      // must never be reflected into presentation state.
      source.emitNamedEvent(stale.event_type, stale);
    });

    expect(result.current.events).toHaveLength(1);
    expect(result.current.events[0].event_id).toBe(completed.event_id);
  });
});
