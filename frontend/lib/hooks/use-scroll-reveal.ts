"use client";

import { useEffect, useRef } from "react";
import { useReducedMotionSafe } from "@/lib/hooks/use-reduced-motion-safe";

/**
 * Phase 8: arms a CSS entrance sequence to run when its container is
 * actually scrolled to, without ever hiding content from a reader whose
 * JavaScript has not arrived.
 *
 * The container is server rendered with `data-argus-reveal="shown"`, so the
 * entrance is already attached and running at first paint. That is the
 * important property: a reader with no JavaScript, a slow bundle, or a
 * failed hydration receives the whole composition, animated once, rather
 * than a section held blank behind an observer that never fires.
 *
 * On mount this hook only intervenes when the container is genuinely BELOW
 * the fold, in which case the entrance the browser has already started was
 * playing to nobody. It is reset to `"pending"`, which detaches the
 * animation and holds the pre entrance state, and re-armed to `"shown"` the
 * first time the container actually enters view. An element the reader can
 * already see at load is left exactly as it is: the sequence reconstructs
 * from scroll position instead of replaying something they scrolled past.
 *
 * Everything here is written straight to the DOM through a ref. There is no
 * component state, so arming a chapter costs zero React renders, which is
 * what keeps the homepage's "scroll never re-renders" property intact.
 *
 * Reduced motion opts out entirely: the attribute is cleared, no rule in the
 * Phase 8 CSS block matches, and the composition renders settled.
 */
export function useScrollReveal<T extends HTMLElement>(enabled = true) {
  const ref = useRef<T | null>(null);
  const shouldReduceMotion = useReducedMotionSafe();

  useEffect(() => {
    const node = ref.current;
    if (!node) return;

    if (shouldReduceMotion || !enabled) {
      node.removeAttribute("data-argus-reveal");
      return;
    }

    // Already on screen, or close enough that it will be within one flick:
    // leave the running entrance alone.
    const rect = node.getBoundingClientRect();
    if (rect.top < window.innerHeight * 0.92) {
      node.setAttribute("data-argus-reveal", "shown");
      return;
    }

    node.setAttribute("data-argus-reveal", "pending");

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          node.setAttribute("data-argus-reveal", "shown");
          observer.disconnect();
        }
      },
      { threshold: 0.08, rootMargin: "0px 0px -8% 0px" },
    );
    observer.observe(node);

    return () => observer.disconnect();
  }, [enabled, shouldReduceMotion]);

  return ref;
}
