"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchBackendHealth } from "@/lib/api/health";

/**
 * Canonical health states (Phase H). "waking" is a real, valid state in
 * the type, but nothing in this codebase ever produces it -- there is no
 * backend/platform signal available yet to distinguish a cold start from
 * a generically slow or down backend (see app/api/health/route.ts). Do
 * not infer "waking" from request duration alone.
 */
export type BackendHealthState = "checking" | "live" | "unavailable" | "unknown" | "waking";

const POLL_INTERVAL_MS = 60_000;

export function useBackendHealth(): {
  state: BackendHealthState;
  checkedAt: string | undefined;
} {
  const query = useQuery({
    queryKey: ["backend-health"],
    queryFn: fetchBackendHealth,
    refetchInterval: POLL_INTERVAL_MS,
    refetchOnWindowFocus: true,
    retry: false,
  });

  // The query itself never blocks initial render (Phase H requirement) --
  // this hook is only ever consulted by a client component that mounts
  // after the page has already painted.
  const state: BackendHealthState = query.isLoading ? "checking" : (query.data?.status ?? "unknown");

  return { state, checkedAt: query.data?.checkedAt };
}
