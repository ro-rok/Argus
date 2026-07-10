/**
 * M10.4: the Evidence Graph presentation model.
 *
 * This is a *derived* projection, not a new source of truth -- every field
 * traces back to a real, already-accepted artifact (a showcase replay
 * transcript's `causal_fields`/`grounding_status`, its evidence appendix, or
 * the REAL-INC-005 V3 falsification report) or, for live incidents, the
 * existing `IncidentPresentationProjection`. See
 * `lib/investigation/evidence-graph-projection.ts` for the builders and the
 * source-authority rules they enforce.
 *
 * Graph-semantics constraint (non-negotiable, see ROADMAP M10.4): a claim's
 * relationship to its cited evidence is only ever `"cites"` -- the real
 * backend `EvidenceReference.relationship` literal (`supports`/
 * `contradicts`/`context`) is dropped by `build_replay.py` before it reaches
 * the bundled showcase artifacts (only `evidence_id` survives), so this
 * frontend has no basis to claim anything more specific than "cited". A V3
 * semantic-support verdict (`supported`/`unsupported`/`contradicted`/
 * `insufficient_evidence`/`not_assessable`) is a *validation result*
 * attached to the claim/evidence pair, never promoted into its own edge
 * type.
 */

import type { Maybe } from "./projection-types";
import type { StatusValue } from "@/lib/design/semantics";

/** Mirrors `REMEDIATION_GATING_SEMANTIC_FIELDS` in
 * `backend/app/agent/investigation/nodes.py:48` -- only these two assertion
 * fields ever gate automated remediation. */
export const REMEDIATION_GATING_SEMANTIC_FIELDS = ["root_cause_component", "failure_mechanism"] as const;

export type EvidenceGraphSource = "showcase_replay" | "live";

export interface EvidenceGraphMetadata {
  incidentId: string;
  source: EvidenceGraphSource;
  /** False when no per-claim evidence citation data exists for this
   * incident/source (always false for `source: "live"` today -- see the
   * live builder). The UI must render an honest unavailable state rather
   * than an empty-looking graph when this is false. */
  claimLevelDataAvailable: boolean;
  /** Populated whenever `claimLevelDataAvailable` is false, or whenever a
   * partial/degraded state applies to the whole graph (not just one field). */
  unavailableReason: string | null;
  /** The specific bundled artifact(s) this graph was derived from, for
   * engineering-mode provenance display. */
  sourceEventId: string | null;
}

/** A real causal assertion (one field of `StructuredCausalHypothesis` /
 * `StructuredCausalHypothesisV3`), e.g. `failure_mechanism`. Field names are
 * whatever the source event's `causal_fields` object actually contains --
 * never a fixed/invented list. */
export interface EvidenceGraphClaimNode {
  assertionField: string;
  value: string;
  evidenceIds: string[];
  uncertainty: number | null;
  sourceEventId: string;
  contractVersion: "causal_hypothesis_v2" | "causal_hypothesis_v3";
}

export interface EvidenceGraphEvidenceNode {
  evidenceId: string;
  kind: "tool_evidence" | "retrieved_context";
  toolName: string | null;
  args: Record<string, unknown> | null;
  summary: string;
  detail: string | null;
  /** Parsed from the tool result's own `detail` JSON when present (e.g.
   * `search_logs`'s `match_count`). `null` means "not present in this
   * evidence's payload", never a fabricated zero. */
  matchCount: number | null;
  provenanceClass: string;
}

export type EvidenceGraphEdgeRelationship = "cites";

/** The only relationship the bundled showcase artifacts can prove between a
 * claim and evidence -- see the module doc comment. */
export interface EvidenceGraphEdge {
  claimField: string;
  evidenceId: string;
  relationship: EvidenceGraphEdgeRelationship;
  /** False when the cited `evidenceId` was not found in the incident's
   * evidence appendix -- the edge is still rendered (the citation is real),
   * but the target evidence node is not. */
  evidenceAvailable: boolean;
  evidenceUnavailableReason: string | null;
}

export interface StructuralGroundingResult {
  /** The raw backend-authored text, e.g. "valid (ARGUS_CAUSAL_GROUNDING_V2
   * applied to V3 fields)" -- kept verbatim for provenance. */
  rawStatus: string;
  /** Derived via the single shared normalizer
   * (`lib/investigation/structural-grounding.ts`), reused unchanged from
   * the M10.3 homepage grounding case study. */
  statusValue: StatusValue;
  contractVersion: "ARGUS_CAUSAL_GROUNDING_V2";
}

export interface SemanticGroundingResult {
  /** The real `SemanticSupportStatus` literal, passed through unchanged --
   * never relabeled or collapsed into the V2 vocabulary. */
  status: string;
  reasonCodes: string[];
  /** The semantic judge's own explanation text, extracted from the
   * `semantic_judge_reason:` prefixed reason code when present. `null` when
   * no judge reason exists (e.g. a deterministic-guard verdict, which never
   * calls the judge). */
  judgeReason: string | null;
  validatorProvenance: string;
  structuralValidity: boolean;
}

/** Structural and semantic grounding are always represented separately --
 * never conflated into one "grounded" status. Either may be unavailable
 * independently of the other. */
export interface EvidenceGraphGroundingResult {
  claimField: string;
  structural: Maybe<StructuralGroundingResult>;
  semantic: Maybe<SemanticGroundingResult>;
}

export interface RemediationPolicyEvaluation {
  blocked: boolean;
  policyName: string;
  reason: string;
}

export interface RemediationHistoricalDecision {
  blocked: boolean;
  reason: string;
}

/**
 * Three distinct concepts that must never be collapsed into one:
 *  - `historicalDecision`: what actually happened during the original
 *    investigation run (only ever `available` if a real execution record
 *    proves it -- for REAL-INC-001..005 this is always `unavailable`,
 *    because V3 was not live in the remediation loop for any of them).
 *  - `policyEvaluation`: what the *current* stable backend policy rule
 *    (`semantic_grounding_remediation_block_reason`,
 *    `nodes.py:510-538`) would deterministically decide given this claim's
 *    real semantic-grounding verdict. Explicitly labeled "current policy
 *    evaluation", never "historical decision".
 *  - the absence of either is rendered as an honest unavailable state, not
 *    inferred from the other.
 */
export interface EvidenceGraphSafetyDecision {
  claimField: string;
  historicalDecision: Maybe<RemediationHistoricalDecision>;
  policyEvaluation: Maybe<RemediationPolicyEvaluation>;
}

export interface EvidenceGraphProjection {
  metadata: EvidenceGraphMetadata;
  claims: EvidenceGraphClaimNode[];
  evidence: EvidenceGraphEvidenceNode[];
  edges: EvidenceGraphEdge[];
  groundingResults: EvidenceGraphGroundingResult[];
  /** Only ever populated for claim fields in `REMEDIATION_GATING_SEMANTIC_FIELDS`
   * that are actually present as claims on this incident. */
  safetyDecisions: EvidenceGraphSafetyDecision[];
}
