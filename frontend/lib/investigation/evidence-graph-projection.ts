/**
 * M10.4: pure builders that derive an `EvidenceGraphProjection` from
 * already-accepted artifacts. No network calls, no mutable state -- same
 * shape of contract as `event-reducer.ts`/`showcase-reducer.ts`.
 *
 * Source-authority rules enforced here (see ROADMAP M10.4 "SOURCE
 * AUTHORITY AND ARTIFACT JOIN RULES"):
 *
 *  field                  | authoritative artifact                  | join key
 *  ------------------------|------------------------------------------|------------------
 *  claim field/value       | latest agent-authored causal_hypothesis_v3
 *                            event's `causal_fields`; falls back to the
 *                            latest causal_hypothesis_v2 event only when
 *                            no v3 event exists for the incident         | assertion field name
 *  claim evidence_ids      | same event's `causal_fields[field].evidence_ids` | evidence_id string
 *  evidence node fields    | the incident's evidence appendix          | evidence_id
 *  V2 structural status    | the same claim event's `grounding_status` (shared
 *                            normalizer, `structural-grounding.ts`)      | event_id
 *  V3 semantic status      | REAL-INC-005's falsification report is the
 *                            *only* per-incident V3 artifact that exists
 *                            today -- never applied to another incident   | assertion_field, gated on
 *                                                                            incident_id === REAL-INC-005
 *  judge reason            | `reason_codes[]` entries prefixed
 *                            `semantic_judge_reason:`                    | assertion_field
 *  policy evaluation       | deterministic mirror of the backend's
 *                            `semantic_grounding_remediation_block_reason`
 *                            (`nodes.py:510-538`)                        | assertion_field
 *
 * Mismatch behavior: if the falsification report's asserted failure_mechanism
 * text disagrees with the replay transcript's own claim text, ALL semantic
 * grounding for the incident is treated as unavailable (fail closed) rather
 * than silently reconciled -- mirrors the existing guard in
 * `lib/homepage/grounding-case-study.ts`.
 */

import type { ReplayEvent, ReplayTranscript, ShowcaseEvidenceAppendix } from "./replay-types";
import type { RealInc005Falsification } from "./comparison-types";
import type { IncidentPresentationProjection } from "./projection-types";
import { available, unavailable, type Maybe } from "./projection-types";
import { deriveStructuralGroundingStatusValue } from "./structural-grounding";
import {
  REMEDIATION_GATING_SEMANTIC_FIELDS,
  type EvidenceGraphClaimNode,
  type EvidenceGraphEdge,
  type EvidenceGraphEvidenceNode,
  type EvidenceGraphGroundingResult,
  type EvidenceGraphProjection,
  type EvidenceGraphSafetyDecision,
  type SemanticGroundingResult,
  type StructuralGroundingResult,
} from "./evidence-graph-types";

const SEMANTIC_JUDGE_REASON_PREFIX = "semantic_judge_reason:";
const SEMANTIC_GROUNDING_CONTRACT_VERSION = "ARGUS_CAUSAL_GROUNDING_V3";
/** The only incident with a bundled per-incident V3 falsification artifact
 * today (`showcase/semantic-grounding/real-inc-005-falsification.json`).
 * There is no equivalent artifact for REAL-INC-001/002/003/004 -- do not
 * fabricate one by reusing this incident's verdicts elsewhere. */
const ONLY_INCIDENT_WITH_V3_FALSIFICATION_ARTIFACT = "REAL-INC-005";

function isAssertionShape(raw: unknown): raw is { value: string; evidence_ids: unknown; uncertainty?: unknown } {
  if (!raw || typeof raw !== "object") return false;
  const record = raw as Record<string, unknown>;
  return typeof record.value === "string" && Array.isArray(record.evidence_ids);
}

/** Picks the single authoritative claim event: the latest agent-authored
 * `causal_hypothesis_v3` event if one exists, else the latest
 * `causal_hypothesis_v2` event. Explicitly excludes evaluator-verdict
 * events sharing the same `phase` values (`presentation_role: null`,
 * `causal_fields` holding boolean dimension-match flags, not assertions). */
function findAuthoritativeCausalHypothesisEvent(events: ReplayEvent[]): ReplayEvent | null {
  const sorted = [...events].sort((a, b) => a.sequence_index - b.sequence_index);
  const isClaimEvent = (e: ReplayEvent) => e.presentation_role === "agent_said" && e.causal_fields !== null;

  const v3Events = sorted.filter((e) => e.phase === "causal_hypothesis_v3" && isClaimEvent(e));
  if (v3Events.length > 0) return v3Events[v3Events.length - 1];

  const v2Events = sorted.filter((e) => e.phase === "causal_hypothesis_v2" && isClaimEvent(e));
  if (v2Events.length > 0) return v2Events[v2Events.length - 1];

  return null;
}

function parseMatchCount(detail: string | null): number | null {
  if (!detail) return null;
  try {
    const parsed = JSON.parse(detail) as { match_count?: unknown };
    return typeof parsed.match_count === "number" ? parsed.match_count : null;
  } catch {
    return null;
  }
}

function deriveStructuralResult(event: ReplayEvent): Maybe<StructuralGroundingResult> {
  if (!event.grounding_status) {
    return unavailable(`No V2 structural-grounding status was recorded for event ${event.event_id}.`);
  }
  return available({
    rawStatus: event.grounding_status,
    statusValue: deriveStructuralGroundingStatusValue(event.grounding_status),
    contractVersion: "ARGUS_CAUSAL_GROUNDING_V2",
  });
}

/** Resolves whether the passed falsification report may honestly be used
 * for this incident's claims. Returns `null` (with no reason) when the
 * report simply doesn't apply to this incident -- that is expected, not an
 * error. Returns a mismatch reason only when the report claims to be about
 * this incident's failure_mechanism but disagrees with the replay
 * transcript's own text. */
function resolveApplicableFalsification(
  incidentId: string,
  claims: EvidenceGraphClaimNode[],
  falsification: RealInc005Falsification | null,
): { report: RealInc005Falsification | null; mismatchReason: string | null } {
  if (!falsification || incidentId !== ONLY_INCIDENT_WITH_V3_FALSIFICATION_ARTIFACT) {
    return { report: null, mismatchReason: null };
  }
  const failureMechanismClaim = claims.find((claim) => claim.assertionField === "failure_mechanism");
  if (failureMechanismClaim && failureMechanismClaim.value !== falsification.failure_mechanism.asserted_value) {
    return {
      report: null,
      mismatchReason:
        `The V3 falsification report's asserted failure_mechanism value ("${falsification.failure_mechanism.asserted_value}") ` +
        `does not match the replay transcript's own causal field ("${failureMechanismClaim.value}") -- refusing to combine mismatched records.`,
    };
  }
  return { report: falsification, mismatchReason: null };
}

function deriveSemanticResult(
  assertionField: string,
  report: RealInc005Falsification | null,
  mismatchReason: string | null,
): Maybe<SemanticGroundingResult> {
  if (mismatchReason) return unavailable(mismatchReason);
  if (!report) return unavailable("Semantic grounding was not captured for this historical artifact.");

  const assertion = report.all_assertions.find((entry) => entry.assertion_field === assertionField);
  if (!assertion) {
    return unavailable(`No semantic grounding (V3) result was recorded for the "${assertionField}" assertion in this incident's falsification artifact.`);
  }

  const judgeReasonCode = assertion.reason_codes.find((code) => code.startsWith(SEMANTIC_JUDGE_REASON_PREFIX));
  return available({
    status: assertion.semantic_support_status,
    reasonCodes: assertion.reason_codes,
    judgeReason: judgeReasonCode ? judgeReasonCode.slice(SEMANTIC_JUDGE_REASON_PREFIX.length) : null,
    validatorProvenance: assertion.validator_provenance,
    structuralValidity: assertion.structural_validity,
  });
}

/** Deterministic mirror of `semantic_grounding_remediation_block_reason`
 * (`backend/app/agent/investigation/nodes.py:510-538`): only a `supported`
 * verdict passes; every other status blocks, fail-closed. This is a
 * *current policy evaluation*, not a claim about what happened historically
 * -- see `EvidenceGraphSafetyDecision`'s doc comment. */
function buildSafetyDecision(claimField: string, groundingResults: EvidenceGraphGroundingResult[]): EvidenceGraphSafetyDecision {
  const historicalDecision = unavailable(
    "This historical incident was investigated with the semantic-grounding remediation gate disabled " +
      "(ARGUS_CAUSAL_GROUNDING_V3 was not live in the remediation loop for any of REAL-INC-001..005) -- " +
      "no historical safety-gate execution result exists for this claim.",
  );

  const semantic = groundingResults.find((result) => result.claimField === claimField)?.semantic;
  if (!semantic || !semantic.available) {
    return {
      claimField,
      historicalDecision,
      policyEvaluation: unavailable("A current policy evaluation requires a semantic grounding (V3) verdict for this assertion, which is not available."),
    };
  }

  const blocked = semantic.value.status !== "supported";
  return {
    claimField,
    historicalDecision,
    policyEvaluation: available({
      blocked,
      policyName: "ARGUS semantic remediation gate",
      reason: blocked
        ? `${SEMANTIC_GROUNDING_CONTRACT_VERSION}: ${claimField} is '${semantic.value.status}' (not 'supported') -- an unsupported/contradicted/insufficiently-evidenced root cause or mechanism cannot positively justify automated remediation.`
        : `${SEMANTIC_GROUNDING_CONTRACT_VERSION}: ${claimField} is 'supported' -- does not itself block remediation (other gating fields may still block).`,
    }),
  };
}

export function buildEvidenceGraphFromReplay(
  replay: ReplayTranscript,
  evidenceAppendix: ShowcaseEvidenceAppendix,
  falsification: RealInc005Falsification | null,
): Maybe<EvidenceGraphProjection> {
  const claimEvent = findAuthoritativeCausalHypothesisEvent(replay.timeline_events);
  if (!claimEvent || !claimEvent.causal_fields) {
    return unavailable(`No claim-level causal hypothesis was recorded for ${replay.incident_id} in this bundled replay transcript.`);
  }

  const claims: EvidenceGraphClaimNode[] = [];
  for (const [field, raw] of Object.entries(claimEvent.causal_fields)) {
    if (!isAssertionShape(raw)) continue;
    claims.push({
      assertionField: field,
      value: raw.value,
      evidenceIds: (raw.evidence_ids as unknown[]).filter((id): id is string => typeof id === "string"),
      uncertainty: typeof raw.uncertainty === "number" ? raw.uncertainty : null,
      sourceEventId: claimEvent.event_id,
      contractVersion: claimEvent.phase === "causal_hypothesis_v3" ? "causal_hypothesis_v3" : "causal_hypothesis_v2",
    });
  }

  if (claims.length === 0) {
    return unavailable(`The causal hypothesis event ${claimEvent.event_id} for ${replay.incident_id} carried no recognizable assertion fields.`);
  }

  const evidenceById = new Map(evidenceAppendix.entries.map((entry) => [entry.evidence_id, entry]));
  const edges: EvidenceGraphEdge[] = [];
  const includedEvidenceIds = new Set<string>();

  for (const claim of claims) {
    for (const evidenceId of claim.evidenceIds) {
      const entry = evidenceById.get(evidenceId);
      edges.push({
        claimField: claim.assertionField,
        evidenceId,
        relationship: "cites",
        evidenceAvailable: Boolean(entry),
        evidenceUnavailableReason: entry
          ? null
          : `Evidence "${evidenceId}" cited by ${claim.assertionField} was not found in the bundled evidence appendix for ${replay.incident_id}.`,
      });
      if (entry) includedEvidenceIds.add(evidenceId);
    }
  }

  const evidence: EvidenceGraphEvidenceNode[] = [...includedEvidenceIds].map((evidenceId) => {
    const entry = evidenceById.get(evidenceId)!;
    return {
      evidenceId: entry.evidence_id,
      kind: entry.kind,
      toolName: entry.tool_name,
      args: entry.tool_args_scrubbed,
      summary: entry.summary,
      detail: entry.detail,
      matchCount: parseMatchCount(entry.detail),
      provenanceClass: entry.provenance_class,
    };
  });

  const structural = deriveStructuralResult(claimEvent);
  const { report: applicableFalsification, mismatchReason } = resolveApplicableFalsification(replay.incident_id, claims, falsification);

  const groundingResults: EvidenceGraphGroundingResult[] = claims.map((claim) => ({
    claimField: claim.assertionField,
    structural,
    semantic: deriveSemanticResult(claim.assertionField, applicableFalsification, mismatchReason),
  }));

  const safetyDecisions = REMEDIATION_GATING_SEMANTIC_FIELDS.filter((field) => claims.some((claim) => claim.assertionField === field)).map((field) =>
    buildSafetyDecision(field, groundingResults),
  );

  return available({
    metadata: {
      incidentId: replay.incident_id,
      source: "showcase_replay",
      claimLevelDataAvailable: true,
      unavailableReason: null,
      sourceEventId: claimEvent.event_id,
    },
    claims,
    evidence,
    edges,
    groundingResults,
    safetyDecisions,
  });
}

/**
 * Live incidents: the `node.completed` payload the backend emits for
 * `hypothesis_generator` (`event_payloads.py`'s `_hypothesis_generator_summary`)
 * carries only aggregate `structured_causal_status`/`structured_causal_status_v3`
 * strings and grounding-error *counts* -- never per-assertion field values,
 * evidence_ids, or a claim/evidence join. There is therefore no honest way
 * to build claim-level graph nodes/edges for a live investigation from the
 * current event stream. This returns an honest partial state rather than
 * fabricating claim or edge data; the raw V2/V3 status strings remain
 * visible elsewhere (via `IncidentPresentationProjection.hypothesis`).
 */
export function buildEvidenceGraphFromLiveProjection(projection: IncidentPresentationProjection): Maybe<EvidenceGraphProjection> {
  if (!projection.hypothesis.available) {
    return unavailable("This live investigation has not reached hypothesis generation yet.");
  }

  return available({
    metadata: {
      incidentId: projection.incidentId,
      source: "live",
      claimLevelDataAvailable: false,
      unavailableReason:
        "Claim-level evidence citations are not available for live investigations: the live event stream's " +
        "node.completed payload for hypothesis_generator carries only aggregate structured-causal-status strings, " +
        "not per-assertion evidence_ids. Only showcase replay incidents currently expose per-claim evidence citations.",
      sourceEventId: null,
    },
    claims: [],
    evidence: [],
    edges: [],
    groundingResults: [],
    safetyDecisions: [],
  });
}
