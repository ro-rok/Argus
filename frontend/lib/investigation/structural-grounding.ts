/**
 * The single shared ARGUS_CAUSAL_GROUNDING_V2 status normalizer. Originally
 * written for the M10.3 homepage grounding case study
 * (`lib/homepage/grounding-case-study.ts`) and extracted here in M10.4 so
 * the Evidence Graph reuses the exact same parsing rule instead of
 * maintaining a second interpretation of the same backend encoding.
 */

import type { StatusValue } from "@/lib/design/semantics";

/**
 * `grounding_status` is always constructed by the backend as
 * `f"{'valid' if grounding_valid else 'invalid'} (...)"` (confirmed against
 * `backend/evaluations/replay/build_replay.py`) -- so checking the leading
 * token is reading a real, stable backend encoding, not guessing. An
 * unrecognized prefix (or a missing field) fails safe to `"unavailable"`
 * (gray) -- never a positive-looking default.
 */
export function deriveStructuralGroundingStatusValue(rawGroundingStatus: string): StatusValue {
  const normalized = rawGroundingStatus.trim().toLowerCase();
  if (normalized.startsWith("valid")) return "supported";
  if (normalized.startsWith("invalid")) return "failed";
  return "unavailable";
}

/** Display labels keyed by the canonical status VALUE (never by incident),
 * so the label always tracks whatever `deriveStructuralGroundingStatusValue`
 * actually resolves to -- if the underlying data ever changed to "failed",
 * this label changes with it instead of silently staying "grounded". This
 * is presentation text for structural (V2) grounding specifically -- never
 * reuse it for a semantic (V3) status, which must keep its own vocabulary
 * (`supported`/`unsupported`/`contradicted`/`insufficient_evidence`/
 * `not_assessable`). */
export const STRUCTURAL_GROUNDING_STATUS_LABELS: Partial<Record<StatusValue, string>> = {
  supported: "Structurally grounded",
  failed: "Structurally invalid",
  unavailable: "Structural grounding not assessable",
};
