/**
 * Joins the Theater's evidence list (`IncidentPresentationProjection.evidence`)
 * with the Evidence Graph's claim citations, so one evidence item can show
 * both what was observed and which model claims cite it.
 *
 * Pure and derived. A citation stays a citation: this module never
 * upgrades "claim X cites evidence Y" into "Y supports X". Grounding
 * verdicts are carried next to the claim, exactly as the graph projection
 * resolved them. When the graph has no claim-level data, `citedBy` is
 * `null` (unknown), never `[]` (which would claim "cited by nothing").
 */

import type { EvidencePresentation, Maybe } from "@/lib/investigation/projection-types";
import type {
  EvidenceGraphClaimNode,
  EvidenceGraphGroundingResult,
  EvidenceGraphProjection,
} from "@/lib/investigation/evidence-graph-types";

export interface EvidenceCitation {
  claim: EvidenceGraphClaimNode;
  grounding: EvidenceGraphGroundingResult | null;
}

export interface EvidenceAnalysisItem {
  evidence: EvidencePresentation;
  /** Parsed by the graph builder from the tool result; null = not present. */
  matchCount: number | null;
  /** null = claim-level citation data is unavailable for this source. */
  citedBy: EvidenceCitation[] | null;
}

export interface EvidenceAnalysis {
  items: EvidenceAnalysisItem[];
  citationsAvailable: boolean;
  citationsUnavailableReason: string | null;
  /** Claim citations whose evidence id is not in the evidence list. */
  danglingCitations: { claimField: string; evidenceId: string }[];
  coverage: {
    total: number;
    toolObservations: number;
    retrievedContext: number;
    /** null when citation data is unavailable. */
    cited: number | null;
    /** Tool results whose own payload recorded zero matches. */
    zeroMatch: number;
  };
}

export function buildEvidenceAnalysis(evidence: EvidencePresentation[], graph: Maybe<EvidenceGraphProjection>): EvidenceAnalysis {
  const graphValue = graph.available ? graph.value : null;
  const citationsAvailable = Boolean(graphValue?.metadata.claimLevelDataAvailable);
  const citationsUnavailableReason = !graph.available
    ? graph.reason
    : citationsAvailable
      ? null
      : (graphValue?.metadata.unavailableReason ?? "No claim-level citation data exists for this investigation.");

  const claimsByField = new Map((graphValue?.claims ?? []).map((claim) => [claim.assertionField, claim]));
  const groundingByField = new Map((graphValue?.groundingResults ?? []).map((result) => [result.claimField, result]));
  const matchCountById = new Map((graphValue?.evidence ?? []).map((node) => [node.evidenceId, node.matchCount]));

  const citationsByEvidence = new Map<string, EvidenceCitation[]>();
  for (const edge of graphValue?.edges ?? []) {
    const claim = claimsByField.get(edge.claimField);
    if (!claim) continue;
    const list = citationsByEvidence.get(edge.evidenceId) ?? [];
    if (!list.some((existing) => existing.claim.assertionField === claim.assertionField)) {
      list.push({ claim, grounding: groundingByField.get(claim.assertionField) ?? null });
    }
    citationsByEvidence.set(edge.evidenceId, list);
  }

  const knownIds = new Set(evidence.map((item) => item.evidenceId));
  const danglingCitations = citationsAvailable
    ? (graphValue?.edges ?? [])
        .filter((edge) => !knownIds.has(edge.evidenceId))
        .map((edge) => ({ claimField: edge.claimField, evidenceId: edge.evidenceId }))
    : [];

  const items: EvidenceAnalysisItem[] = evidence.map((item) => ({
    evidence: item,
    matchCount: matchCountById.get(item.evidenceId) ?? null,
    citedBy: citationsAvailable ? (citationsByEvidence.get(item.evidenceId) ?? []) : null,
  }));

  return {
    items,
    citationsAvailable,
    citationsUnavailableReason,
    danglingCitations,
    coverage: {
      total: items.length,
      toolObservations: items.filter((item) => item.evidence.kind === "tool_observation").length,
      retrievedContext: items.filter((item) => item.evidence.kind === "retrieved_context").length,
      cited: citationsAvailable ? items.filter((item) => (item.citedBy?.length ?? 0) > 0).length : null,
      zeroMatch: items.filter((item) => item.matchCount === 0).length,
    },
  };
}

export type EvidenceKindFilter = "all" | "tool_observation" | "retrieved_context";

export function filterEvidence(
  items: EvidenceAnalysisItem[],
  { kind, query, citedOnly }: { kind: EvidenceKindFilter; query: string; citedOnly: boolean },
): EvidenceAnalysisItem[] {
  const terms = query.toLowerCase().split(/\s+/).filter(Boolean);
  return items.filter((item) => {
    if (kind !== "all" && item.evidence.kind !== kind) return false;
    if (citedOnly && !(item.citedBy && item.citedBy.length > 0)) return false;
    if (terms.length === 0) return true;
    const haystack = [item.evidence.evidenceId, item.evidence.sourceName, item.evidence.summary ?? "", item.evidence.detail ?? ""]
      .join(" ")
      .toLowerCase();
    return terms.every((term) => haystack.includes(term));
  });
}

/** "failure_mechanism" -> "Failure mechanism". Display only; the raw field
 * name is always shown beside it in mono. */
export function humanizeField(field: string): string {
  const spaced = field.replace(/_/g, " ").trim();
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

/** Relative offset from incident start, e.g. "+12.4s". */
export function formatRelativeMs(ms: number | null): string | null {
  if (ms === null || !Number.isFinite(ms)) return null;
  if (ms < 1000) return `+${Math.round(ms)}ms`;
  const seconds = ms / 1000;
  if (seconds < 60) return `+${seconds.toFixed(1)}s`;
  const minutes = Math.floor(seconds / 60);
  return `+${minutes}m ${Math.round(seconds % 60)}s`;
}
