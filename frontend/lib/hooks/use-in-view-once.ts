"use client";

import { useEffect, useRef, useState } from "react";

/** Fires exactly once, the first time the referenced element enters the
 * viewport -- used to bound the hero's autoplay to "plays once on scroll
 * into view," never an idle loop (Visual Law 3). */
export function useInViewOnce<T extends Element>(threshold = 0.4): [React.RefObject<T | null>, boolean] {
  const ref = useRef<T | null>(null);
  const [hasEntered, setHasEntered] = useState(false);

  useEffect(() => {
    const node = ref.current;
    if (!node || hasEntered) return;

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setHasEntered(true);
          observer.disconnect();
        }
      },
      { threshold },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [hasEntered, threshold]);

  return [ref, hasEntered];
}
