"use client";

import type { ReactNode } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import {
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
 */

type MotionPrimitiveProps = {
  children: ReactNode;
  className?: string;
  /** Stable key so the primitive re-triggers only when the underlying data
   * actually changes, never merely on re-render. */
  motionKey?: string | number;
};

export function FadeInNewData({ children, className, motionKey }: MotionPrimitiveProps) {
  const shouldReduceMotion = useReducedMotion();
  return (
    <motion.div
      key={motionKey}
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
  const shouldReduceMotion = useReducedMotion();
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
  const shouldReduceMotion = useReducedMotion();
  return (
    <motion.span
      key={motionKey}
      className={className}
      initial={shouldReduceMotion ? "animate" : "initial"}
      animate="animate"
      variants={resolveStatusBadge}
      style={{ display: "inline-flex" }}
    >
      {children}
    </motion.span>
  );
}

/** Wrap the active workspace/panel content; swap `motionKey` when the
 * active surface changes (e.g. Story <-> Engineering). */
export function SlideWorkspaceChange({ children, className, motionKey }: MotionPrimitiveProps) {
  const shouldReduceMotion = useReducedMotion();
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

/** A status pulse that only ever animates while `active` is true (Visual
 * Law 3: "status pulse during actual running state only"). Reduced motion
 * disables the pulse but keeps the dot visible. */
export function StatusPulseDot({
  active,
  className,
}: {
  active: boolean;
  className?: string;
}) {
  const shouldReduceMotion = useReducedMotion();
  if (!active || shouldReduceMotion) {
    return <span className={className} />;
  }
  return (
    <span className={`relative inline-flex ${className ?? ""}`}>
      <motion.span
        className="absolute inline-flex h-full w-full rounded-full bg-current opacity-60"
        animate={{ scale: [1, 1.8], opacity: [0.6, 0] }}
        transition={{ duration: 1.4, repeat: Infinity, ease: "easeOut" }}
      />
      <span className="relative inline-flex h-full w-full rounded-full bg-current" />
    </span>
  );
}
