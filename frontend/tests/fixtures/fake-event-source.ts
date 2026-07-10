import { vi } from "vitest";
import type { InvestigationEventType } from "@/lib/investigation/event-types";

/**
 * A realistic browser-`EventSource` double, shared by every test that
 * exercises the Live Adapter (`lib/investigation/event-stream.ts`) or
 * anything built on top of it. Unlike a naive fake that routes every
 * emitted frame through `onmessage`, this models the actual SSE dispatch
 * invariant the M10.2 SSE-correction pass fixed a real bug against: a
 * frame with an explicit `event: <type>` field dispatches ONLY to
 * listeners registered via `addEventListener(type, ...)` -- it never
 * invokes `onmessage`, which fires only for frames with no `event:` field
 * (the implicit `"message"` type). The real backend
 * (`backend/app/api/routes/events.py::format_sse_event()`) always sets an
 * explicit `event:` field for every investigation event, so `emitMessage()`
 * below exists only to prove the fake's own fidelity -- production code
 * does not register `onmessage` at all after this correction.
 */
export class FakeEventSource {
  static instances: FakeEventSource[] = [];
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSED = 2;

  readyState = FakeEventSource.CONNECTING;
  url: string;
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  private listeners = new Map<string, Set<(event: { type: string; data: string }) => void>>();

  constructor(url: string) {
    this.url = url;
    FakeEventSource.instances.push(this);
  }

  addEventListener(type: string, callback: (event: { type: string; data: string }) => void) {
    if (!this.listeners.has(type)) this.listeners.set(type, new Set());
    this.listeners.get(type)!.add(callback);
  }

  removeEventListener(type: string, callback: (event: { type: string; data: string }) => void) {
    this.listeners.get(type)?.delete(callback);
  }

  listenerCount(type: string): number {
    return this.listeners.get(type)?.size ?? 0;
  }

  close() {
    this.readyState = FakeEventSource.CLOSED;
  }

  emitOpen() {
    this.readyState = FakeEventSource.OPEN;
    this.onopen?.();
  }

  /** Models a real named SSE frame (`event: <type>\ndata: <json>`) --
   * dispatches only to `addEventListener(type, ...)` listeners. */
  emitNamedEvent(type: string, data: unknown) {
    const listeners = this.listeners.get(type);
    if (!listeners) return;
    const event = { type, data: JSON.stringify(data) };
    for (const listener of Array.from(listeners)) {
      listener(event);
    }
  }

  /** Models a named frame whose `data:` is NOT valid JSON -- bypasses
   * `JSON.stringify` so the payload really is malformed on the wire, not
   * merely a JSON-encoded non-object. */
  emitNamedEventRaw(type: string, rawData: string) {
    const listeners = this.listeners.get(type);
    if (!listeners) return;
    const event = { type, data: rawData };
    for (const listener of Array.from(listeners)) {
      listener(event);
    }
  }

  /** Models an UNNAMED default-type SSE frame (`data: <json>` with no
   * `event:` field) -- dispatches through `onmessage` only. The real
   * backend never emits this shape for an investigation event; this
   * exists solely to prove the fake accurately distinguishes the two
   * dispatch paths. */
  emitMessage(data: unknown) {
    this.onmessage?.({ data: JSON.stringify(data) });
  }

  emitError() {
    this.onerror?.();
  }
}

export function installFakeEventSource(): { restore: () => void } {
  const original = window.EventSource;
  FakeEventSource.instances = [];
  // @ts-expect-error -- test double, narrower than the real EventSource interface.
  window.EventSource = FakeEventSource;
  return {
    restore: () => {
      window.EventSource = original;
      vi.unstubAllEnvs();
    },
  };
}

export function buildEvent(
  overrides: Partial<Record<string, unknown>> & { event_type: InvestigationEventType; sequence: number },
) {
  return {
    schema_version: "ARGUS_INVESTIGATION_EVENT_V1",
    event_id: `incident:inc-1:event:${overrides.sequence}`,
    incident_id: "inc-1",
    occurred_at: "2026-07-10T00:00:00Z",
    producer: "graph",
    node_name: "triage",
    payload: {},
    ...overrides,
  };
}
