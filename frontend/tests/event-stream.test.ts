import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { openInvestigationEventStream } from "@/lib/investigation/event-stream";

class FakeEventSource {
  static instances: FakeEventSource[] = [];
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSED = 2;

  readyState = FakeEventSource.CONNECTING;
  url: string;
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;

  constructor(url: string) {
    this.url = url;
    FakeEventSource.instances.push(this);
  }

  close() {
    this.readyState = FakeEventSource.CLOSED;
  }

  emitOpen() {
    this.readyState = FakeEventSource.OPEN;
    this.onopen?.();
  }

  emitMessage(data: unknown) {
    this.onmessage?.({ data: JSON.stringify(data) });
  }

  emitError() {
    this.onerror?.();
  }
}

const VALID_EVENT = {
  schema_version: "ARGUS_INVESTIGATION_EVENT_V1",
  event_id: "incident:inc-1:event:1",
  incident_id: "inc-1",
  sequence: 1,
  event_type: "node.started",
  occurred_at: "2026-07-10T00:00:00Z",
  producer: "graph",
  node_name: "triage",
  payload: {},
};

describe("openInvestigationEventStream", () => {
  const originalEventSource = window.EventSource;

  beforeEach(() => {
    FakeEventSource.instances = [];
    // @ts-expect-error -- test double, narrower than the real EventSource interface.
    window.EventSource = FakeEventSource;
  });

  afterEach(() => {
    window.EventSource = originalEventSource;
    vi.unstubAllEnvs();
  });

  it("reports 'unavailable' without opening a connection when EventSource does not exist", () => {
    // @ts-expect-error -- deliberately simulating an environment without EventSource.
    window.EventSource = undefined;
    const states: string[] = [];
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: () => {}, onStateChange: (s) => states.push(s) });
    expect(states).toEqual(["unavailable"]);
    expect(FakeEventSource.instances).toHaveLength(0);
  });

  it("transitions connecting -> open and delivers a parsed, validated event", () => {
    const states: string[] = [];
    const events: unknown[] = [];
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: (e) => events.push(e), onStateChange: (s) => states.push(s) });

    const source = FakeEventSource.instances[0];
    expect(source.url).toContain("/api/argus/incidents/inc-1/events");
    source.emitOpen();
    source.emitMessage(VALID_EVENT);

    expect(states).toEqual(["connecting", "open"]);
    expect(events).toEqual([VALID_EVENT]);
  });

  it("silently drops a malformed event instead of crashing or forwarding garbage", () => {
    const events: unknown[] = [];
    openInvestigationEventStream({ incidentId: "inc-1", onEvent: (e) => events.push(e), onStateChange: () => {} });
    const source = FakeEventSource.instances[0];
    source.emitMessage({ not: "a real event" });
    source.emitMessage("not even json-parseable as an object");
    expect(events).toEqual([]);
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

  it("close() closes the underlying connection and reports 'closed'", () => {
    const states: string[] = [];
    const handle = openInvestigationEventStream({ incidentId: "inc-1", onEvent: () => {}, onStateChange: (s) => states.push(s) });
    handle.close();
    expect(FakeEventSource.instances[0].readyState).toBe(FakeEventSource.CLOSED);
    expect(states).toEqual(["connecting", "closed"]);
  });
});
