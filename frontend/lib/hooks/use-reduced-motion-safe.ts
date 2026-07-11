"use client";

import { useEffect, useState } from "react";
import { useReducedMotion as useFramerReducedMotion } from "motion/react";

/**
 * A hydration-safe wrapper around `motion/react`'s own `useReducedMotion()`.
 *
 * Framer Motion's hook (`motion-dom`'s `initPrefersReducedMotion()`) reads
 * `window.matchMedia("(prefers-reduced-motion)")` synchronously during
 * render, the moment a component using it first mounts on the client. On
 * the server there is no `window`, so the same hook always resolves to a
 * falsy default there. When the browser's real preference is "reduce",
 * this means the client's first render (during hydration) already reports
 * `true`, while the server rendered assuming `false`, a genuine markup
 * mismatch between what the server sent and what the client paints first,
 * not merely a later, expected update.
 *
 * This hook pins its own reported value to `false` (matching the server's
 * fixed default) through the client's first render, then swaps to the real
 * browser value inside an effect, which only runs after hydration has
 * already committed and is therefore never compared against server markup.
 */
export function useReducedMotionSafe(): boolean {
  const actualPreference = useFramerReducedMotion();
  const [isHydrated, setIsHydrated] = useState(false);

  useEffect(() => {
    setIsHydrated(true);
  }, []);

  return isHydrated ? Boolean(actualPreference) : false;
}
