import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { openInvestigationEventStream } from "@/lib/investigation/event-stream";
import { INVESTIGATION_EVENT_TYPES } from "@/lib/investigation/event-types";
import { buildEvent, FakeEventSource, installFakeEventSource } from "./fixtures/fake-event-source";

const VALID_EVENT = buildEvent({ event_type: "node.started", sequence: 1 });

describe("openInvestigationEventStream", () => {
  let restore: () => void;

  beforeEach(() => {
    restore = installFakeEventSource().restore;
  });

  afterEach(() => {
    restore();
  });

  it("reports 'unavailable' without opening a connection when EventSource does not exist", () => {
    // @ts-expect-error -- deliberately simulating an environment without EventSource.
    window.EventSource = undefined;
    const states: string[] = [];
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: () => {}, onStateChange: (s) => states.push(s) });
    expect(states).toEqual(["unavailable"]);
    expect(FakeEventSource.instances).toHaveLength(0);
  });

  it("transitions connecting -> open", () => {
    const states: string[] = [];
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: () => {}, onStateChange: (s) => states.push(s) });
    const source = FakeEventSource.instances[0];
    expect(source.url).toContain("/api/argus/incidents/inc-1/events");
    source.emitOpen();
    expect(states).toEqual(["connecting", "open"]);
  });

  it("REGRESSION: delivers a real named SSE event (event: node.started) to onEvent -- this is the exact defect this correction pass fixes", () => {
    const events: unknown[] = [];
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: (e) => events.push(e), onStateChange: () => {} });
    const source = FakeEventSource.instances[0];
    source.emitOpen();

    // The real backend never emits an unnamed default-type frame for an
    // investigation event -- proving onmessage alone would receive
    // nothing is exactly the bug this pass fixes.
    source.emitMessage(VALID_EVENT);
    expect(events).toEqual([]);

    source.emitNamedEvent(VALID_EVENT.event_type, VALID_EVENT);
    expect(events).toEqual([VALID_EVENT]);
  });

  it("does NOT rely on onmessage at all -- no onmessage handler is ever registered", () => {
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: () => {}, onStateChange: () => {} });
    const source = FakeEventSource.instances[0];
    expect(source.onmessage).toBeNull();
  });

  it("registers exactly one listener per closed event type, and no others", () => {
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: () => {}, onStateChange: () => {} });
    const source = FakeEventSource.instances[0];
    for (const eventType of INVESTIGATION_EVENT_TYPES) {
      expect(source.listenerCount(eventType)).toBe(1);
    }
    expect(source.listenerCount("message")).toBe(0);
    expect(source.listenerCount("some.unregistered.type")).toBe(0);
  });

  it("silently drops invalid JSON on a named event instead of crashing", () => {
    const events: unknown[] = [];
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: (e) => events.push(e), onStateChange: () => {} });
    const source = FakeEventSource.instances[0];
    expect(() => source.emitNamedEventRaw("node.completed", "{not valid json")).not.toThrow();
    expect(events).toEqual([]);
  });

  it("silently drops a named event whose parsed JSON is not a valid InvestigationEvent shape", () => {
    const events: unknown[] = [];
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: (e) => events.push(e), onStateChange: () => {} });
    const source = FakeEventSource.instances[0];
    source.emitNamedEvent("node.completed", { not: "a real event" });
    source.emitNamedEvent("node.completed", "just a json string, not an object");
    source.emitNamedEvent("node.completed", 42);
    expect(events).toEqual([]);
  });

  it("fails closed on a schema_version mismatch instead of coercing it into V1 handling (M10.10 Phase 14)", () => {
    const events: unknown[] = [];
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: (e) => events.push(e), onStateChange: () => {} });
    const source = FakeEventSource.instances[0];
    source.emitNamedEvent("node.completed", { ...VALID_EVENT, schema_version: "ARGUS_INVESTIGATION_EVENT_V2" });
    source.emitNamedEvent("node.completed", { ...VALID_EVENT, schema_version: undefined });
    expect(events).toEqual([]);

    source.emitNamedEvent("node.completed", VALID_EVENT);
    expect(events).toEqual([VALID_EVENT]);
  });

  it("reports 'error' on a transient error while the browser keeps trying to reconnect", () => {
    const states: string[] = [];
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: () => {}, onStateChange: (s) => states.push(s) });
    const source = FakeEventSource.instances[0];
    source.readyState = FakeEventSource.CONNECTING;
    source.emitError();
    expect(states).toEqual(["connecting", "error"]);
  });

  it("reports 'closed' once the browser has genuinely given up (readyState CLOSED)", () => {
    const states: string[] = [];
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: () => {}, onStateChange: (s) => states.push(s) });
    const source = FakeEventSource.instances[0];
    source.readyState = FakeEventSource.CLOSED;
    source.emitError();
    expect(states).toEqual(["connecting", "closed"]);
  });

  it("close() closes the underlying connection, removes all named listeners, and reports 'closed'", () => {
    const states: string[] = [];
    const events: unknown[] = [];
    const handle = openInvestigationEventStream({ incidentId: "inc-1", onEvent: (e) => events.push(e), onStateChange: (s) => states.push(s) });
    const source = FakeEventSource.instances[0];

    handle.close();

    expect(source.readyState).toBe(FakeEventSource.CLOSED);
    expect(states).toEqual(["connecting", "closed"]);
    for (const eventType of INVESTIGATION_EVENT_TYPES) {
      expect(source.listenerCount(eventType)).toBe(0);
    }

    // A stale/late frame after close must never reach onEvent (proves the
    // listeners were really removed, not merely the connection marked
    // closed).
    source.emitNamedEvent(VALID_EVENT.event_type, VALID_EVENT);
    expect(events).toEqual([]);
  });

  it("close() is safe to call more than once", () => {
    const states: string[] = [];
    const handle = openInvestigationEventStream({ incidentId: "inc-1", onEvent: () => {}, onStateChange: (s) => states.push(s) });
    handle.close();
    expect(() => handle.close()).not.toThrow();
    // "closed" is only reported once, not once per close() call.
    expect(states.filter((s) => s === "closed")).toHaveLength(1);
  });
});

describe("FakeEventSource fidelity", () => {
  it("named event dispatch does not automatically call onmessage", () => {
    const source = new FakeEventSource("http://example.test/events");
    const onMessageSpy = vi.fn();
    source.onmessage = onMessageSpy;
    const namedSpy = vi.fn();
    source.addEventListener("node.completed", namedSpy);

    source.emitNamedEvent("node.completed", { hello: "world" });

    expect(namedSpy).toHaveBeenCalledTimes(1);
    expect(onMessageSpy).not.toHaveBeenCalled();
  });

  it("removeEventListener stops further dispatch to that listener", () => {
    const source = new FakeEventSource("http://example.test/events");
    const spy = vi.fn();
    source.addEventListener("node.completed", spy);
    source.removeEventListener("node.completed", spy);
    source.emitNamedEvent("node.completed", {});
    expect(spy).not.toHaveBeenCalled();
  });
});

describe("openInvestigationEventStream: every closed event type", () => {
  let restore: () => void;

  beforeEach(() => {
    restore = installFakeEventSource().restore;
  });

  afterEach(() => {
    restore();
  });

  it.each(INVESTIGATION_EVENT_TYPES)("delivers a real named '%s' event to onEvent exactly once", (eventType) => {
    const received: unknown[] = [];
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: (e) => received.push(e), onStateChange: () => {} });
    const source = FakeEventSource.instances[0];
    const event = buildEvent({ event_type: eventType, sequence: 1 });

    source.emitNamedEvent(eventType, event);

    expect(received).toHaveLength(1);
    expect(received[0]).toEqual(event);
  });
});
