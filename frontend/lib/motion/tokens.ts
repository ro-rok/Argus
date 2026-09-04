/**
 * Visual Law 3 -- motion represents state change, nothing else. There is no
 * global spring reused everywhere; editorial surfaces (homepage,
 * engineering, architecture overview) move slower and larger, instrument
 * surfaces (future Investigation Theater, Lab, evidence panels) move
 * faster and more precisely. See components/motion/ for the primitives
 * that consume these tokens and lib/motion/variants.ts for the reserved,
 * not-yet-bound future motion contracts.
 */

/**
 * Easing curves, declared before the duration/category tables below so the
 * category table can reference them directly. `motionEasing` re-exports
 * this object unchanged; existing consumers are unaffected.
 */
const motionEasingRef = {
  editorial: [0.16, 1, 0.3, 1] as const,
  instrument: [0.4, 0, 0.2, 1] as const,
  settle: [0.22, 0.61, 0.36, 1] as const,
  exit: [0.4, 0, 1, 1] as const,
};

export const motionDuration = {
  /** Hover, focus, and compact feedback. */
  micro: 0.14,
  /** Tabs, navigation indicators, and controls. */
  control: 0.22,
  /** Detail/inspector replacement after a known selection change. */
  inspector: 0.3,
  /** Phase 8: a status/verdict resolving from one real state to another. */
  state: 0.36,
  /** Phase 8: one relationship between two records being drawn. Longer than
   * a state change because a line has to be readable as it is drawn, and
   * shorter than editorial because it is still an operational statement. */
  relationship: 0.44,
  /** Reserved for non-operational editorial composition only. */
  narrative: 0.56,
  /** Compatibility aliases retained for existing consumers. */
  editorial: 0.56,
  base: 0.22,
  instrument: 0.14,
} as const;

/**
 * Phase 8: the interaction grammar. Six categories, each answering exactly
 * one question, each bound to a duration already in `motionDuration` above
 * rather than to a fresh arbitrary number. Reach for a category name at the
 * call site; do not invent a seventh timing.
 *
 * The point of naming them is negative as much as positive: if a proposed
 * animation does not fit one of these six answers, it is decoration and
 * belongs nowhere in ARGUS.
 *
 * A category is consumed in one of two ways, and both resolve to the same
 * number: spread into a `motion` transition from here, or referenced in CSS
 * through the matching `--motion-*` custom property in app/globals.css.
 * `tests/motion-grammar.test.ts` reads that stylesheet and asserts the two
 * tables agree, so "one motion system" stays a fact rather than a claim.
 */
export const MOTION_CATEGORY = {
  /** "Your input landed." Hover, press, focus arrival, arrow nudge. */
  control: { duration: motionDuration.micro, ease: motionEasingRef.instrument },
  /** "This is now the selected thing." Tabs, rows, claims, marks. */
  selection: { duration: motionDuration.control, ease: motionEasingRef.instrument },
  /** "The panel beside your selection has been replaced." */
  inspect: { duration: motionDuration.inspector, ease: motionEasingRef.settle },
  /** "A real recorded state resolved into a different real state." */
  stateChange: { duration: motionDuration.state, ease: motionEasingRef.settle },
  /** "This relationship between two records is being shown to you." Never
   * "this evidence supports this claim" (see drawEvidenceConnection). */
  relationship: { duration: motionDuration.relationship, ease: motionEasingRef.instrument },
  /** "A composed statement is arriving." Editorial surfaces only. */
  editorial: { duration: motionDuration.narrative, ease: motionEasingRef.editorial },
} as const;

export type MotionCategory = keyof typeof MOTION_CATEGORY;

/**
 * The band each category is allowed to live in, in seconds.
 *
 * Kept separate from the transition objects above so a category can be
 * spread straight into a `motion` transition without carrying a key the
 * animation library has no use for. `tests/motion-grammar.test.ts` checks
 * every category against its band, which is what stops the vocabulary
 * drifting back into a pile of arbitrary numbers one retune at a time.
 */
export const MOTION_CATEGORY_BAND: Record<MotionCategory, readonly [number, number]> = {
  control: [0.08, 0.16],
  selection: [0.12, 0.22],
  // Upper bound is 300ms rather than 280ms on purpose. `inspector` is a
  // Phase 1 duration contract already used across the Theater, the Evidence
  // Graph and every route view switcher; retuning a shipped token by 20ms to
  // fit a rounder band would be churn with no reader visible benefit, and
  // inventing a second "inspect" duration alongside it would be worse.
  inspect: [0.16, 0.3],
  stateChange: [0.22, 0.4],
  relationship: [0.25, 0.5],
  editorial: [0.4, 0.8],
};

export const motionEasing = motionEasingRef;

/**
 * Reserved semantic motion contracts (Phase K) -- documented intent only,
 * NOT implemented as components in M10.1. M10.2+ binds these to real
 * IncidentPresentationEvent transitions once that view-model exists.
 *
 *   startNode
 *     Trigger: node.started event observed.
 *     Intent: a compact "activating" pulse on the node's status dot only
 *     (never the whole card) -- fast (instrument duration), 1-2 cycles,
 *     then settles to a steady active indicator. Never a continuous idle
 *     animation.
 *
 *   completeNode
 *     Trigger: node.completed/failed/skipped event observed.
 *     Intent: status badge resolves from "active" to its terminal semantic
 *     color via `resolveStatusBadge` (implemented below); a single settle,
 *     not a loop.
 *
 *   drawEvidenceConnection
 *     Trigger: a causal assertion's evidence_references becomes visible
 *     (Evidence Graph, M10.2+).
 *     Intent: an SVG line-draw (stroke-dashoffset animation) from claim to
 *     evidence node -- communicates "this citation just appeared." Phase 3:
 *     control-duration on first reveal (operational, not editorial),
 *     instrument-duration on later updates; never implies data flow.
 *
 *   blockPolicyGate
 *     Trigger: a remediation-safety override fires (e.g. M9.7's
 *     semantic-grounding remediation block).
 *     Intent: a short, deliberate "closing" motion on the gate control
 *     (never a shake/error-jiggle -- ARGUS treats a policy block as a
 *     correct, calm outcome, not an error state) paired with a gold/red
 *     status change, instrument duration.
 */

export const RESERVED_MOTION_CONTRACTS = [
  "startNode",
  "completeNode",
  "drawEvidenceConnection",
  "blockPolicyGate",
] as const;
