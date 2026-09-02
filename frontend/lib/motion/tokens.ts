/**
 * Visual Law 3 -- motion represents state change, nothing else. There is no
 * global spring reused everywhere; editorial surfaces (homepage,
 * engineering, architecture overview) move slower and larger, instrument
 * surfaces (future Investigation Theater, Lab, evidence panels) move
 * faster and more precisely. See components/motion/ for the primitives
 * that consume these tokens and lib/motion/variants.ts for the reserved,
 * not-yet-bound future motion contracts.
 */

export const motionDuration = {
  /** Hover, focus, and compact feedback. */
  micro: 0.14,
  /** Tabs, navigation indicators, and controls. */
  control: 0.22,
  /** Detail/inspector replacement after a known selection change. */
  inspector: 0.3,
  /** Reserved for non-operational editorial composition only. */
  narrative: 0.56,
  /** Compatibility aliases retained for existing consumers. */
  editorial: 0.56,
  base: 0.22,
  instrument: 0.14,
} as const;

export const motionEasing = {
  /** Expo-out -- deliberate settle, used on editorial surfaces. */
  editorial: [0.16, 1, 0.3, 1] as const,
  /** Standard precise ease, used on instrument/status transitions. */
  instrument: [0.4, 0, 0.2, 1] as const,
  /** Controlled handoff for known content changes; never a truth delay. */
  settle: [0.22, 0.61, 0.36, 1] as const,
};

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
