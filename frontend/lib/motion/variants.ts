import type { Variants } from "motion/react";
import { motionDuration, motionEasing } from "@/lib/motion/tokens";

/**
 * The four M10.1 motion primitives with a real consumer (Phase K). Every
 * primitive answers "what just happened?" -- none animate on idle. See
 * components/motion/ for the reduced-motion-aware wrapper components that
 * apply these.
 */

/** New data arriving into an already-visible surface (e.g. a value that
 * was "Checking" resolving to a real value). Fast, instrument-timed. */
export const fadeInNewData: Variants = {
  hidden: { opacity: 0, y: 4 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: motionDuration.micro, ease: motionEasing.instrument },
  },
};

/** The active workspace/content panel changes (e.g. Story <-> Engineering
 * mode, or a future tab/panel switch). Base-timed, directional. */
export const slideWorkspaceChange: Variants = {
  hidden: { opacity: 0, x: 8 },
  visible: {
    opacity: 1,
    x: 0,
    transition: { duration: motionDuration.inspector, ease: motionEasing.settle },
  },
  exit: {
    opacity: 0,
    x: -8,
    transition: { duration: motionDuration.micro, ease: motionEasing.instrument },
  },
};

/** A status badge resolves from one semantic state to another (e.g.
 * Checking -> Live). A single settle, never a loop. */
export const resolveStatusBadge: Variants = {
  initial: { scale: 0.94, opacity: 0 },
  animate: {
    scale: 1,
    opacity: 1,
    transition: { duration: motionDuration.micro, ease: motionEasing.instrument },
  },
};

/** Technical metadata (evidence IDs, contract versions, provider names)
 * revealing once its container has settled -- editorial-adjacent surfaces
 * get a slightly slower, more deliberate reveal than instrument surfaces. */
export const revealMetadata: Variants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { duration: motionDuration.control, delay: 0.04, ease: motionEasing.settle },
  },
};

/**
 * M10.4: implements the previously-reserved `drawEvidenceConnection`
 * contract (`lib/motion/tokens.ts`) -- an SVG line-draw (via `pathLength`,
 * motion/react's built-in stroke-dashoffset technique) from a claim to its
 * cited evidence.
 *
 * Phase 3: the Evidence Graph is an operational proof interface, not an
 * editorial surface -- a citation connector must never read as a 560ms
 * narrative flourish or imply data "flowing" into a claim. First reveal is
 * `control` (220ms), later updates `micro`. Reduced motion renders the
 * final geometry immediately (see `DrawEvidenceConnection`). */
export function drawEvidenceConnection(firstReveal: boolean): Variants {
  return {
    hidden: { pathLength: 0, opacity: 0 },
    visible: {
      pathLength: 1,
      opacity: 1,
      transition: {
        duration: firstReveal ? motionDuration.control : motionDuration.micro,
        ease: motionEasing.instrument,
      },
    },
  };
}
