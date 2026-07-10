/**
 * M10.2 Phase E: the Live Adapter's transport layer. Opens a real
 * `EventSource` against the same-origin SSE proxy
 * (`app/api/argus/incidents/{id}/events/route.ts`, which forwards to the
 * real `GET /incidents/{id}/events` -- see `lib/api/proxy.ts`). Never
 * fakes a stream: if `EventSource` is unavailable (non-browser
 * environment) or the backend API base URL is unconfigured, this reports
 * an honest "unavailable" connection state instead of pretending to
 * connect.
 */

import { investigationEventStreamUrl } from "@/lib/api/investigations";
import { isApiBaseUrlConfigured } from "@/lib/env/client";
import { isInvestigationEvent, type InvestigationEvent } from "./event-types";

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
  source.onmessage = (message: MessageEvent<string>) => {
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

  return {
    close: () => {
      source.close();
      onStateChange("closed");
    },
  };
}
