/**
 * M10.2 Phase E (corrected in the M10.2 SSE protocol-correctness pass):
 * the Live Adapter's transport layer. Opens a real `EventSource` against
 * the same-origin SSE proxy (`app/api/argus/incidents/{id}/events/
 * route.ts`, which forwards to the real `GET /incidents/{id}/events` --
 * see `lib/api/proxy.ts`). Never fakes a stream: if `EventSource` is
 * unavailable (non-browser environment) or the backend API base URL is
 * unconfigured, this reports an honest "unavailable" connection state
 * instead of pretending to connect.
 *
 * Named-event correction (read from source, not assumed):
 * `backend/app/api/routes/events.py::format_sse_event()` always writes an
 * explicit `event: <event_type>` field -- one of the 15 closed
 * `ARGUS_INVESTIGATION_EVENT_V1` types -- and NEVER emits an unnamed
 * default-type (`message`) frame for a real investigation event. Per the
 * SSE spec, a frame with an explicit `event:` field dispatches through
 * `EventSource.addEventListener(eventType, ...)`, NOT through
 * `EventSource.onmessage` (`onmessage` only fires for frames with no
 * `event:` field, i.e. the implicit `"message"` type). The prior
 * implementation registered only `source.onmessage`, so it opened a
 * connection successfully (`onopen` fired) while silently receiving ZERO
 * investigation events from the real backend -- every named frame was
 * dispatched to a listener that was never registered. This module now
 * registers one listener per member of the canonical
 * `INVESTIGATION_EVENT_TYPES` vocabulary (imported from `event-types.ts`,
 * the single source of truth -- never duplicated here) and does not set
 * `onmessage` at all, since the backend never emits the frame shape that
 * would reach it.
 */

import { investigationEventStreamUrl } from "@/lib/api/investigations";
import { isApiBaseUrlConfigured } from "@/lib/env/client";
import { INVESTIGATION_EVENT_TYPES, isInvestigationEvent, type InvestigationEvent } from "./event-types";

export type EventStreamConnectionState = "unavailable" | "connecting" | "open" | "closed" | "error";

export interface EventStreamHandle {
  close: () => void;
}

export interface OpenEventStreamOptions {
  incidentId: string;
  afterSequence?: number;
  onEvent: (event: InvestigationEvent) => void;
  onStateChange: (state: EventStreamConnectionState) => void;
}

export function openInvestigationEventStream(options: OpenEventStreamOptions): EventStreamHandle {
  const { incidentId, afterSequence, onEvent, onStateChange } = options;

  if (typeof window === "undefined" || typeof window.EventSource === "undefined") {
    onStateChange("unavailable");
    return { close: () => {} };
  }
  if (!isApiBaseUrlConfigured()) {
    onStateChange("unavailable");
    return { close: () => {} };
  }

  const url = investigationEventStreamUrl(incidentId, afterSequence);
  onStateChange("connecting");
  const source = new EventSource(url);

  source.onopen = () => onStateChange("open");
  source.onerror = () => {
    // The browser's native EventSource auto-reconnects on a transient
    // error (using Last-Event-ID) unless `readyState === CLOSED`. Report
    // "error" transiently, but only report "closed" once the browser has
    // genuinely given up.
    onStateChange(source.readyState === EventSource.CLOSED ? "closed" : "error");
  };

  const handleNamedEvent = (event: Event) => {
    const message = event as MessageEvent<string>;
    let parsed: unknown;
    try {
      parsed = JSON.parse(message.data);
    } catch {
      return;
    }
    if (isInvestigationEvent(parsed)) {
      onEvent(parsed);
    }
  };

  // One listener per real, closed-vocabulary event type -- never a
  // wildcard/onmessage listener (see this module's docstring). Every
  // registration uses the SAME handler reference so `close()` can remove
  // each one by identity.
  for (const eventType of INVESTIGATION_EVENT_TYPES) {
    source.addEventListener(eventType, handleNamedEvent);
  }

  let closed = false;
  return {
    close: () => {
      if (closed) return;
      closed = true;
      for (const eventType of INVESTIGATION_EVENT_TYPES) {
        source.removeEventListener(eventType, handleNamedEvent);
      }
      source.close();
      onStateChange("closed");
    },
  };
}
