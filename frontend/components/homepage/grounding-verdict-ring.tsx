"use client";

import { motion } from "motion/react";
import { useReducedMotionSafe } from "@/lib/hooks/use-reduced-motion-safe";
import { MOTION_CATEGORY } from "@/lib/motion/tokens";

/**
 * Phase 8: the two grounding checks, drawn as what they actually are.
 *
 * A structural check asks a question that can be answered completely, and
 * its ring closes. A semantic check asks a different question, and on
 * REAL-INC-005 the answer was that the cited evidence does not support the
 * claim -- so its ring is drawn from the same origin, in the same way, and
 * stops. It is never allowed to close.
 *
 * The gap IS the verdict. It is not a loading state, not an in-progress
 * indicator, and not a softer way of saying "failed": the whole point of
 * chapter 05 is that the second check is a different question from the
 * first, and the two marks are identical in every respect except whether
 * they complete.
 *
 * Deliberately not a shake, a flash, or a red explosion. A policy or
 * grounding outcome in ARGUS is a correct, calm result of asking the right
 * question, never an error the interface should panic about.
 *
 * `aria-hidden` throughout: every one of these marks restates a verdict the
 * adjacent status badge and prose already carry in words.
 */

/** How much of the semantic ring is deliberately never drawn. */
export const SEMANTIC_RING_OPEN_FRACTION = 0.28;

export function GroundingVerdictRing({
  kind,
  size = 30,
}: {
  kind: "closes" | "stops";
  /** Rendered edge length in px. */
  size?: number;
}) {
  const shouldReduceMotion = useReducedMotionSafe();
  const closes = kind === "closes";
  const target = closes ? 1 : 1 - SEMANTIC_RING_OPEN_FRACTION;
  const radius = size / 2 - 2;

  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      aria-hidden="true"
      className="shrink-0 overflow-visible"
    >
      {/* The seat the check is measured against, so an unfinished ring reads
          as an arc that stopped rather than as a mark that is simply small. */}
      <circle
        cx={size / 2}
        cy={size / 2}
        r={radius}
        fill="none"
        stroke="var(--rule-standard)"
        strokeWidth={1}
      />
      <motion.circle
        cx={size / 2}
        cy={size / 2}
        r={radius}
        fill="none"
        stroke={closes ? "var(--semantic-supported)" : "var(--semantic-failed)"}
        strokeWidth={2}
        strokeLinecap="round"
        // Start at the top and travel clockwise, so both checks are read the
        // same way and only their endpoints differ.
        transform={`rotate(-90 ${size / 2} ${size / 2})`}
        initial={shouldReduceMotion ? { pathLength: target } : { pathLength: 0 }}
        animate={{ pathLength: target }}
        transition={
          shouldReduceMotion
            ? { duration: 0 }
            : {
                ...MOTION_CATEGORY.relationship,
                // The semantic check waits before it starts. That pause is
                // the reader being asked a second, different question, and
                // it is the reason the two verdicts are not read as one.
                delay: closes ? 0 : 0.18,
              }
        }
      />
    </svg>
  );
}
