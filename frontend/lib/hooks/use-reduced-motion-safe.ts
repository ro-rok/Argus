"use client";

import { useSyncExternalStore } from "react";

const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";

function subscribe(onStoreChange: () => void): () => void {
  const mediaQueryList = window.matchMedia(REDUCED_MOTION_QUERY);
  mediaQueryList.addEventListener("change", onStoreChange);
  return () => mediaQueryList.removeEventListener("change", onStoreChange);
}

function getSnapshot(): boolean {
  return window.matchMedia(REDUCED_MOTION_QUERY).matches;
}

function getServerSnapshot(): boolean {
  return false;
}

/**
 * A hydration-safe `prefers-reduced-motion` read, built on
 * `useSyncExternalStore` instead of a raw `matchMedia` read (what
 * `motion/react`'s own `useReducedMotion()` does synchronously during
 * render).
 *
 * On the server there is no `window`, so any hook that reads `matchMedia`
 * directly during render can only resolve to a fixed default there. If the
 * browser's real preference is "reduce", that hook's first CLIENT render
 * (during hydration) already reports `true`, while the server rendered
 * assuming `false`: a genuine markup mismatch between what the server sent
 * and what the client paints first, not merely a later, expected update.
 *
 * `useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot)` is the
 * primitive React ships specifically for this: React uses
 * `getServerSnapshot()` (pinned to `false`) for both the server render and
 * the first client hydration commit, so they are guaranteed to agree. Once
 * hydration has committed, React switches to `getSnapshot()` (the real,
 * live `matchMedia` value) and `subscribe` re-renders on future preference
 * changes; no manual `isHydrated` flag, no `setState` inside a `useEffect`
 * body (the source of the prior implementation's
 * `react-hooks/set-state-in-effect` lint error).
 */
export function useReducedMotionSafe(): boolean {
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}
