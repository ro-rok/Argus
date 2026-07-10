"use client";

import { useQuery } from "@tanstack/react-query";
import { getIncident, InvestigationApiError } from "@/lib/api/investigations";
import { isTerminalIncidentStatus } from "@/lib/investigation/incident-types";

const POLL_INTERVAL_MS = 4_000;

/** Polls the incident snapshot only while it is non-terminal (Phase M --
 * "no unnecessary polling"); a completed/escalated/failed incident is
 * fetched once and never re-polled, since the SSE stream is the live
 * signal source, not this snapshot query. */
export function useIncident(incidentId: string | undefined) {
  return useQuery({
    queryKey: ["incident", incidentId],
    queryFn: () => getIncident(incidentId!),
    enabled: Boolean(incidentId),
    retry: (failureCount, error) => {
      if (error instanceof InvestigationApiError && error.status === 404) return false;
      return failureCount < 2;
    },
    refetchInterval: (query) => {
      const data = query.state.data;
      if (!data) return POLL_INTERVAL_MS;
      return isTerminalIncidentStatus(data.status) ? false : POLL_INTERVAL_MS;
    },
  });
}
