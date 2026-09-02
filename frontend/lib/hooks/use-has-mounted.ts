"use client";

import { useSyncExternalStore } from "react";

const emptySubscribe = () => () => {};

/**
 * `false` on the server and for the first client hydration commit, `true`
 * afterwards. Built on `useSyncExternalStore` with a pinned
 * `getServerSnapshot` for the same reason `useReducedMotionSafe` is: React
 * uses the server snapshot for both the SSR render and the first hydration
 * pass, so the two are guaranteed to agree even if a client-only data source
 * (here, a react-query cache that a warm HTTP cache can populate almost
 * synchronously) would otherwise resolve mid-hydration and produce a markup
 * mismatch.
 *
 * Use it to hold a data view on its loading state until hydration has
 * committed, so the server-rendered loading markup and the client's first
 * paint are identical.
 */
export function useHasMounted(): boolean {
  return useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false,
  );
}
