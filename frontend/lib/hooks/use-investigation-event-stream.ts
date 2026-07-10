"use client";

import { useEffect, useRef, useState } from "react";
import { openInvestigationEventStream, type EventStreamConnectionState } from "@/lib/investigation/event-stream";
import type { InvestigationEvent } from "@/lib/investigation/event-types";

export interface UseInvestigationEventStreamResult {
  events: InvestigationEvent[];
  connectionState: EventStreamConnectionState;
}

/**
 * The Live Adapter's React binding. Accumulates the durable, ordered
 * `ARGUS_INVESTIGATION_EVENT_V1` stream for one incident, deduplicated by
 * `event_id` (delivery is at-least-once-compatible, never exactly-once --
 * see `backend/app/api/routes/events.py`'s own docstring). Connecting with
 * no cursor (`after_sequence` omitted) replays the FULL durable history
 * from the beginning and then keeps tailing live updates -- this is what
 * makes the same adapter serve both "live" and "reconnect and see
 * everything that already happened" without a separate code path.
 *
 * Callers must remount this hook's owning component when `incidentId`
 * changes (e.g. `<LiveInvestigationTheater key={incidentId} ... />`) --
 * initial state is derived lazily from props specifically so this effect
 * never needs to call a state setter synchronously at the top of its body
 * (`react-hooks/set-state-in-effect`); all setState calls here happen
 * inside the EventSource's own async callbacks.
 */
export function useInvestigationEventStream(incidentId: string | undefined, enabled: boolean): UseInvestigationEventStreamResult {
  const [events, setEvents] = useState<InvestigationEvent[]>([]);
  const [connectionState, setConnectionState] = useState<EventStreamConnectionState>(() => (!incidentId || !enabled ? "unavailable" : "connecting"));
  const seenEventIds = useRef<Set<string>>(new Set());

  useEffect(() => {
    if (!incidentId || !enabled) {
      return;
    }

    const handle = openInvestigationEventStream({
      incidentId,
      onStateChange: setConnectionState,
      onEvent: (event) => {
        if (seenEventIds.current.has(event.event_id)) return;
        seenEventIds.current.add(event.event_id);
        setEvents((prev) => [...prev, event].sort((a, b) => a.sequence - b.sequence));
      },
    });

    return () => handle.close();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- incidentId/enabled changes are handled by remounting the owning component (see docstring), not by re-running this effect in place.
  }, []);

  return { events, connectionState };
}
