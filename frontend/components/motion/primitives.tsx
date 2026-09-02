"use client";

import type { ReactNode } from "react";
import { AnimatePresence, motion } from "motion/react";
import { useReducedMotionSafe } from "@/lib/hooks/use-reduced-motion-safe";
import {
  drawEvidenceConnection,
  fadeInNewData,
  resolveStatusBadge,
  revealMetadata,
  slideWorkspaceChange,
} from "@/lib/motion/variants";

/**
 * Reduced-motion-aware wrappers around the Phase K motion primitives.
 * Every one of these renders correctly (content fully visible, state fully
 * communicated) even with animation entirely disabled -- reduced motion
 * removes the transition, never the information.
 *
 * Every wrapper below reads `useReducedMotionSafe()` (not `motion/react`'s
 * own `useReducedMotion()` directly), so the reduced-motion styling only
 * ever applies after hydration has committed, keeping the server-rendered
 * markup and the client's first paint identical. See
 * `lib/hooks/use-reduced-motion-safe.ts` for the full explanation.
 */

type MotionPrimitiveProps = {
  children: ReactNode;
  className?: string;
  /** Stable key so the primitive re-triggers only when the underlying data
   * actually changes, never merely on re-render. */
  motionKey?: string | number;
  /** Optional DOM id, e.g. so a disclosure trigger's `aria-controls` can
   * point at the revealed region. */
  id?: string;
};

export function FadeInNewData({ children, className, motionKey, id }: MotionPrimitiveProps) {
  const shouldReduceMotion = useReducedMotionSafe();
  return (
    <motion.div
      key={motionKey}
      id={id}
      className={className}
      initial={shouldReduceMotion ? "visible" : "hidden"}
      animate="visible"
      variants={fadeInNewData}
    >
      {children}
    </motion.div>
  );
}

export function RevealMetadata({ children, className, motionKey }: MotionPrimitiveProps) {
  const shouldReduceMotion = useReducedMotionSafe();
  return (
    <motion.div
      key={motionKey}
      className={className}
      initial={shouldReduceMotion ? "visible" : "hidden"}
      animate="visible"
      variants={revealMetadata}
    >
      {children}
    </motion.div>
  );
}

export function ResolveStatusBadge({ children, className, motionKey }: MotionPrimitiveProps) {
  const shouldReduceMotion = useReducedMotionSafe();
  return (
    <motion.span
      key={motionKey}
      className={className}
      initial={shouldReduceMotion ? "animate" : "initial"}
      animate="animate"
      variants={resolveStatusBadge}
    >
      {children}
    </motion.span>
  );
}

/** Wrap the active workspace/panel content; swap `motionKey` when the
 * active surface changes (e.g. Story <-> Engineering). */
export function SlideWorkspaceChange({ children, className, motionKey }: MotionPrimitiveProps) {
  const shouldReduceMotion = useReducedMotionSafe();
  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div
        key={motionKey}
        className={className}
        initial={shouldReduceMotion ? "visible" : "hidden"}
        animate="visible"
        exit={shouldReduceMotion ? "visible" : "exit"}
        variants={slideWorkspaceChange}
      >
        {children}
      </motion.div>
    </AnimatePresence>
  );
}

/** Evidence Graph (M10.4): an SVG line from a claim to one cited evidence
 * node. `firstReveal` should be false once the same claim/evidence pair has
 * already been drawn once in this view (e.g. re-selecting a claim), per the
 * reserved contract's "editorial on first reveal, instrument on later
 * updates" intent. Reduced motion draws the full line immediately. */
export function DrawEvidenceConnection({
  x1,
  y1,
  x2,
  y2,
  className,
  motionKey,
  firstReveal = true,
  strokeWidth = 1.5,
}: {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  className?: string;
  motionKey?: string | number;
  firstReveal?: boolean;
  strokeWidth?: number;
}) {
  const shouldReduceMotion = useReducedMotionSafe();
  return (
    <motion.line
      key={motionKey}
      x1={x1}
      y1={y1}
      x2={x2}
      y2={y2}
      strokeWidth={strokeWidth}
      className={className}
      initial={shouldReduceMotion ? "visible" : "hidden"}
      animate="visible"
      variants={drawEvidenceConnection(firstReveal)}
    />
  );
}

/** A compact state marker. The old continuous pulse was intentionally
 * removed: transport/activity must not be made to look more live than the
 * authoritative record establishes. `active` remains in the API because
 * callers still communicate it through their accompanying text label, but
 * it deliberately has no visual effect here. */
export function StatusPulseDot(props: { active: boolean; className?: string }) {
  return <span className={props.className} />;
}
