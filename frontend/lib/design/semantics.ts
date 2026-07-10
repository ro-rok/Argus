/**
 * Visual Law 4 -- the single canonical status -> semantic-role mapping.
 *
 * cyan (observation) / violet (context) / emerald (supported) /
 * amber (insufficient) / red (failed) / gold (human) / gray (unavailable)
 * are the only seven roles that carry meaning anywhere in ARGUS. No other
 * component may invent its own status->color mapping -- import
 * `resolveSemanticRole()` from here instead. This keeps the color
 * vocabulary centralized and prevents the same status from silently
 * drifting to a different color in a component authored later.
 */

export const SEMANTIC_ROLES = [
  "observation",
  "context",
  "supported",
  "insufficient",
  "failed",
  "human",
  "unavailable",
] as const;

export type SemanticRole = (typeof SEMANTIC_ROLES)[number];

/**
 * The full status vocabulary a future Investigation Theater / Lab surface
 * is expected to render (M10.2+). M10.1 only needs the mapping to exist and
 * be correct -- no component here consumes real incident data yet.
 */
export const STATUS_VOCABULARY = [
  "observed",
  "retrieved",
  "supported",
  "verified",
  "insufficient",
  /** ARGUS_CAUSAL_GROUNDING_V3's real `SemanticSupportStatus` literal
   * (`backend/app/agent/investigation/semantic_grounding.py`) -- an alias
   * of the `insufficient` role, not a new color, so a real V3
   * "insufficient_evidence" verdict resolves to amber instead of silently
   * falling back to gray "Unavailable" via `resolveSemanticRole`'s
   * unknown-status fail-safe. */
  "insufficient_evidence",
  "pending_human",
  "failed",
  "contradicted",
  "unsupported",
  "unavailable",
  "skipped",
  "not_assessable",
  "running",
  "completed",
] as const;

export type StatusValue = (typeof STATUS_VOCABULARY)[number];

/**
 * `running` has no fixed semantic color -- it is an active/in-progress
 * state rendered with a neutral tone plus motion (a status pulse), never a
 * semantic hue, per Visual Law 3 ("status pulse during actual running
 * state only"). It resolves to the `unavailable` (gray/neutral) role here
 * for color purposes; callers that need to distinguish "actually running"
 * from "genuinely unavailable" should check `isActiveStatus()` too.
 */
const STATUS_TO_SEMANTIC_ROLE: Record<StatusValue, SemanticRole> = {
  observed: "observation",
  retrieved: "context",
  supported: "supported",
  verified: "supported",
  completed: "supported",
  insufficient: "insufficient",
  insufficient_evidence: "insufficient",
  pending_human: "human",
  failed: "failed",
  contradicted: "failed",
  unsupported: "failed",
  unavailable: "unavailable",
  skipped: "unavailable",
  not_assessable: "unavailable",
  running: "unavailable",
};

const ACTIVE_STATUSES = new Set<StatusValue>(["running", "pending_human"]);

/**
 * Fails safe: an unrecognized status string NEVER throws and NEVER
 * silently resolves to a positive-looking color (e.g. "supported"). It
 * resolves to `unavailable` (gray), the same conservative default the
 * backend's own ARGUS_CAUSAL_GROUNDING_V3 validator uses for
 * `not_assessable` -- a validator/UI that cannot classify something must
 * never be read as tacit approval.
 */
export function resolveSemanticRole(status: string): SemanticRole {
  const known = STATUS_TO_SEMANTIC_ROLE[status as StatusValue];
  return known ?? "unavailable";
}

export function isActiveStatus(status: string): boolean {
  return ACTIVE_STATUSES.has(status as StatusValue);
}

export function isKnownStatus(status: string): status is StatusValue {
  return status in STATUS_TO_SEMANTIC_ROLE;
}

/** Tailwind color-class fragments for each semantic role, derived from the
 * `--color-semantic-*` tokens registered in app/globals.css. Centralized so
 * a component never hand-writes `text-semantic-observation` string
 * literals in more than one place. */
export const SEMANTIC_ROLE_CLASSES: Record<
  SemanticRole,
  { text: string; border: string; bg: string; dot: string; label: string }
> = {
  observation: {
    text: "text-semantic-observation",
    border: "border-semantic-observation/40",
    bg: "bg-semantic-observation/10",
    dot: "bg-semantic-observation",
    label: "Observation",
  },
  context: {
    text: "text-semantic-context",
    border: "border-semantic-context/40",
    bg: "bg-semantic-context/10",
    dot: "bg-semantic-context",
    label: "Context",
  },
  supported: {
    text: "text-semantic-supported",
    border: "border-semantic-supported/40",
    bg: "bg-semantic-supported/10",
    dot: "bg-semantic-supported",
    label: "Supported",
  },
  insufficient: {
    text: "text-semantic-insufficient",
    border: "border-semantic-insufficient/40",
    bg: "bg-semantic-insufficient/10",
    dot: "bg-semantic-insufficient",
    label: "Insufficient",
  },
  failed: {
    text: "text-semantic-failed",
    border: "border-semantic-failed/40",
    bg: "bg-semantic-failed/10",
    dot: "bg-semantic-failed",
    label: "Failed",
  },
  human: {
    text: "text-semantic-human",
    border: "border-semantic-human/40",
    bg: "bg-semantic-human/10",
    dot: "bg-semantic-human",
    label: "Human decision",
  },
  unavailable: {
    text: "text-semantic-unavailable",
    border: "border-semantic-unavailable/40",
    bg: "bg-semantic-unavailable/10",
    dot: "bg-semantic-unavailable",
    label: "Unavailable",
  },
};

/** Human-readable label for each status value, independent of color. */
export const STATUS_LABELS: Record<StatusValue, string> = {
  observed: "Observed",
  retrieved: "Retrieved",
  supported: "Supported",
  verified: "Verified",
  insufficient: "Insufficient evidence",
  insufficient_evidence: "Insufficient evidence",
  pending_human: "Pending human decision",
  failed: "Failed",
  contradicted: "Contradicted",
  unsupported: "Unsupported",
  unavailable: "Unavailable",
  skipped: "Skipped",
  not_assessable: "Not assessable",
  running: "Running",
  completed: "Completed",
};
