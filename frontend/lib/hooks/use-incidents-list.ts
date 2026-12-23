"use client";

import { useQuery } from "@tanstack/react-query";
import { listIncidents } from "@/lib/api/investigations";

/** `enabled` lets callers skip the request entirely when the backend is not
 * configured, instead of issuing a request that can only return 503. */
export function useIncidentsList(options: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: ["incidents"],
    queryFn: listIncidents,
    staleTime: 15_000,
    enabled: options.enabled ?? true,
  });
}
