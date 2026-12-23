"use client";

import { useSyncExternalStore } from "react";

const MINUTE_MS = 60_000;

function subscribe(onChange: () => void) {
  const handle = window.setInterval(onChange, MINUTE_MS);
  return () => window.clearInterval(handle);
}

/** Wall-clock time floored to the minute, for relative timestamps ("3m ago").
 * Stable within a minute so it never causes render churn, refreshed once a
 * minute, and `null` on the server and during hydration so server and client
 * markup always match. */
export function useNow(): number | null {
  return useSyncExternalStore(
    subscribe,
    () => Math.floor(Date.now() / MINUTE_MS) * MINUTE_MS,
    () => null,
  );
}
