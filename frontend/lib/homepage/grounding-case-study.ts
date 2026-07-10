/**
 * M10.3: "A valid citation is not proof" -- the REAL-INC-005 semantic-
 * grounding centerpiece. Every field is read verbatim from three real,
 * already-accepted artifacts (the bundled replay transcript, its evidence
 * appendix, and the REAL-INC-005 falsification report); none is inferred or
 * relabeled here. If the artifacts ever disagree on the asserted claim text,
 * this fails closed to `unavailable` rather than picking one -- per the
 * Data Integrity Law, two accepted artifacts must never be silently
 * reconciled in the more favorable direction.
 */

import type { ReplayTranscript, ShowcaseEvidenceAppendix } from "@/lib/investigation/replay-types";
import type { RealInc005Falsification } from "@/lib/investigation/comparison-types";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";
import type { StatusValue } from "@/lib/design/semantics";

export interface GroundingCaseStudy {
  claimValue: string;
  claimEvidenceIds: string[];
  citationToolName: string;
  citationArgs: Record<string, unknown>;
  citationMatchCount: number | null;
  /** The raw backend-authored `grounding_status` text, e.g. "valid
   * (ARGUS_CAUSAL_GROUNDING_V2 ...)" -- kept verbatim for display/
   * provenance. This is NOT a `StatusBadge` status value; use
   * `structuralGroundingStatusValue` for that. */
  structuralGroundingStatusRaw: string;
  /** A canonical status-vocabulary value derived from the real
   * `grounding_status` text's own valid/invalid encoding (see
   * `backend/evaluations/replay/build_replay.py`'s
   * `f"{'valid' if ... else 'invalid'} (...)"` construction -- a stable,
   * intentional backend contract, not an incidental string parse). This is
   * what the UI passes to `StatusBadge`, reusing the centralized semantic
   * mapping (`resolveSemanticRole`) instead of a hardcoded verdict. An
   * unrecognized prefix fails safe to `"unavailable"`. */
  structuralGroundingStatusValue: StatusValue;
  /** Already a canonical status-vocabulary value from the real V3
   * falsification report (e.g. `"unsupported"`) -- passed straight to
   * `StatusBadge` unchanged. */
  semanticSupportStatus: string;
  semanticJudgeReason: string | null;
  validatorProvenance: string;
}

const FAILURE_MECHANISM_EVENT_ID = "evt-16";
const CITED_EVIDENCE_ID = "incident:REAL-INC-005:tool:search_logs:obs-0";
const SEMANTIC_JUDGE_REASON_PREFIX = "semantic_judge_reason:";

/**
 * `grounding_status` is always constructed by the backend as
 * `f"{'valid' if grounding_valid else 'invalid'} (...)"` (confirmed against
 * `backend/evaluations/replay/build_replay.py`) -- so checking the leading
 * token is reading a real, stable backend encoding, not guessing. An
 * unrecognized prefix (or a missing field) fails safe to `"unavailable"`
 * (gray) -- never a positive-looking default.
 */
function deriveStructuralStatusValue(rawGroundingStatus: string): StatusValue {
  const normalized = rawGroundingStatus.trim().toLowerCase();
  if (normalized.startsWith("valid")) return "supported";
  if (normalized.startsWith("invalid")) return "failed";
  return "unavailable";
}

export function buildGroundingCaseStudy(
  replay: ReplayTranscript,
  evidence: ShowcaseEvidenceAppendix,
  falsification: RealInc005Falsification,
): Maybe<GroundingCaseStudy> {
  const claimEvent = replay.timeline_events.find((event) => event.event_id === FAILURE_MECHANISM_EVENT_ID);
  const claim = claimEvent?.causal_fields?.failure_mechanism;
  if (!claimEvent || !claim || typeof claim.value !== "string") {
    return unavailable(`REAL-INC-005's failure_mechanism causal field was not found at ${FAILURE_MECHANISM_EVENT_ID} in the bundled replay transcript.`);
  }

  const citation = evidence.entries.find((entry) => entry.evidence_id === CITED_EVIDENCE_ID);
  if (!citation || !citation.tool_name || !citation.tool_args_scrubbed) {
    return unavailable("The cited search_logs evidence entry was not found in the bundled REAL-INC-005 evidence appendix.");
  }

  if (falsification.failure_mechanism.asserted_value !== claim.value) {
    return unavailable("The falsification report's asserted failure_mechanism value does not match the replay transcript's causal field -- refusing to combine mismatched records.");
  }

  let citationMatchCount: number | null = null;
  if (citation.detail) {
    try {
      const parsed = JSON.parse(citation.detail) as { match_count?: unknown };
      citationMatchCount = typeof parsed.match_count === "number" ? parsed.match_count : null;
    } catch {
      citationMatchCount = null;
    }
  }

  const reasonCode = falsification.failure_mechanism.v3_reason_codes.find((code) => code.startsWith(SEMANTIC_JUDGE_REASON_PREFIX));
  const structuralGroundingStatusRaw = claimEvent.grounding_status ?? "unknown";

  return available({
    claimValue: claim.value,
    claimEvidenceIds: claim.evidence_ids,
    citationToolName: citation.tool_name,
    citationArgs: citation.tool_args_scrubbed,
    citationMatchCount,
    structuralGroundingStatusRaw,
    structuralGroundingStatusValue: deriveStructuralStatusValue(structuralGroundingStatusRaw),
    semanticSupportStatus: falsification.failure_mechanism.v3_semantic_support_status,
    semanticJudgeReason: reasonCode ? reasonCode.slice(SEMANTIC_JUDGE_REASON_PREFIX.length) : null,
    validatorProvenance: falsification.failure_mechanism.v3_validator_provenance,
  });
}
