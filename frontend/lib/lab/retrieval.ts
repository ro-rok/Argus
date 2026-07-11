/**
 * M10.5 (ARGUS Lab, Retrieval tab): why hybrid retrieval was retained,
 * backed by `showcase/model-validation/embedding_summary.json` (the
 * aggregate Hit@3/Recall@3/MRR/cost embedding-model comparison) and
 * `showcase/retrieval/retrieval_examples.json` (a separate, qualitative
 * per-query RRF ranking spot-check). These two artifacts answer different
 * questions and are kept as two distinct sections -- never merged into one
 * "retrieval benchmark" table.
 *
 * `hybrid_rrf_reference` has no `mrr` field in the real artifact; this is
 * surfaced as `Maybe` unavailable, never computed or defaulted to zero.
 */

import type { EmbeddingValidationSummary, PhaseBRetrievalEvidence } from "@/lib/investigation/lab-types";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";

export interface RetrievalMethodRow {
  label: string;
  method: string;
  hitAt3: number;
  recallAt3: number;
  mrr: Maybe<number>;
  latencyMs: number;
  estimatedCostUsd: Maybe<number>;
  availabilityStatus: Maybe<string>;
}

export interface RetrievalLabView {
  contractVersion: string;
  showcaseLabel: string;
  exampleSemanticFailureQuery: string;
  embeddingModelRows: RetrievalMethodRow[];
  hybridReference: RetrievalMethodRow;
  lexicalReference: RetrievalMethodRow;
  hybridRetentionNarrative: string;
  phaseBSpotCheck: Maybe<{
    contractVersion: string;
    totalCandidateDocuments: number;
    phaseBEligibleDocuments: number;
    queries: PhaseBRetrievalEvidence["queries"];
  }>;
}

export function buildRetrievalLabView(embeddingSummary: EmbeddingValidationSummary, phaseBEvidence: PhaseBRetrievalEvidence | null): Maybe<RetrievalLabView> {
  if (!embeddingSummary.model_summaries || embeddingSummary.model_summaries.length === 0) {
    return unavailable("The embedding-validation summary has no model rows -- refusing to render an empty Retrieval tab.");
  }

  const embeddingModelRows: RetrievalMethodRow[] = embeddingSummary.model_summaries.map((row) => ({
    label: row.model_id,
    method: row.requested_role,
    hitAt3: row.mean_hit_at_3,
    recallAt3: row.mean_recall_at_3,
    mrr: available(row.mrr),
    latencyMs: row.latency_ms,
    estimatedCostUsd: available(row.estimated_cost_usd),
    availabilityStatus: available(row.availability_status),
  }));

  const hybridReference: RetrievalMethodRow = {
    label: "Hybrid RRF (production)",
    method: embeddingSummary.hybrid_rrf_reference.method,
    hitAt3: embeddingSummary.hybrid_rrf_reference.mean_hit_at_3,
    recallAt3: embeddingSummary.hybrid_rrf_reference.mean_recall_at_3,
    mrr:
      embeddingSummary.hybrid_rrf_reference.mrr !== undefined
        ? available(embeddingSummary.hybrid_rrf_reference.mrr)
        : unavailable("MRR was not measured for hybrid_rrf_reference in this artifact."),
    latencyMs: embeddingSummary.hybrid_rrf_reference.latency_ms,
    estimatedCostUsd: unavailable("No embedding-provider cost applies to the lexical component of hybrid retrieval; not measured as a combined figure in this artifact."),
    availabilityStatus: unavailable("Not recorded in this artifact."),
  };

  const lexicalReference: RetrievalMethodRow = {
    label: "Lexical-only",
    method: embeddingSummary.lexical_only_reference.method,
    hitAt3: embeddingSummary.lexical_only_reference.mean_hit_at_3,
    recallAt3: embeddingSummary.lexical_only_reference.mean_recall_at_3,
    mrr:
      embeddingSummary.lexical_only_reference.mrr !== undefined
        ? available(embeddingSummary.lexical_only_reference.mrr)
        : unavailable("MRR was not measured for lexical_only_reference in this artifact."),
    latencyMs: embeddingSummary.lexical_only_reference.latency_ms,
    estimatedCostUsd: unavailable("Not recorded in this artifact (lexical-only makes no embedding-provider call, but a cost figure was not tracked for it)."),
    availabilityStatus: unavailable("Not recorded in this artifact."),
  };

  return available({
    contractVersion: embeddingSummary.contract_version,
    showcaseLabel: embeddingSummary.showcase_label,
    exampleSemanticFailureQuery: embeddingSummary.example_semantic_failure_case_query,
    embeddingModelRows,
    hybridReference,
    lexicalReference,
    hybridRetentionNarrative: embeddingSummary.why_hybrid_retention_recommended,
    phaseBSpotCheck: phaseBEvidence
      ? available({
          contractVersion: phaseBEvidence.contract_version,
          totalCandidateDocuments: phaseBEvidence.corpus_summary.total_candidate_documents,
          phaseBEligibleDocuments: phaseBEvidence.corpus_summary.phase_b_eligible_documents,
          queries: phaseBEvidence.queries,
        })
      : unavailable("The Phase B retrieval spot-check artifact was not available."),
  });
}
