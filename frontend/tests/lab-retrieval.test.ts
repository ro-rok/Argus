import { describe, expect, it } from "vitest";
import { buildRetrievalLabView } from "@/lib/lab/retrieval";
import type { EmbeddingValidationSummary, PhaseBRetrievalEvidence } from "@/lib/investigation/lab-types";

import embeddingSummaryJson from "../public/showcase/model-validation/embedding_summary.json";
import phaseBJson from "../public/showcase/retrieval/retrieval_examples.json";

const embeddingSummary = embeddingSummaryJson as unknown as EmbeddingValidationSummary;
const phaseBEvidence = phaseBJson as unknown as PhaseBRetrievalEvidence;

describe("buildRetrievalLabView against the real bundled artifacts", () => {
  it("reads Hit@3/Recall@3 for each embedding model from the accepted artifact", () => {
    const result = buildRetrievalLabView(embeddingSummary, phaseBEvidence);
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    const small = result.value.embeddingModelRows.find((row) => row.method === "current_production");
    expect(small?.hitAt3).toBe(0.7);
    expect(small?.recallAt3).toBe(0.6);
    const large = result.value.embeddingModelRows.find((row) => row.method === "text_embedding_3_large");
    expect(large?.hitAt3).toBe(0.7);
    expect(large?.recallAt3).toBe(0.65);
  });

  it("hybrid RRF's recall@3 (0.8) is the strongest across the frozen comparison, supporting the retention narrative", () => {
    const result = buildRetrievalLabView(embeddingSummary, phaseBEvidence);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.hybridReference.recallAt3).toBe(0.8);
    const allRecalls = [...result.value.embeddingModelRows.map((r) => r.recallAt3), result.value.lexicalReference.recallAt3];
    expect(Math.max(...allRecalls)).toBeLessThanOrEqual(result.value.hybridReference.recallAt3);
  });

  it("does not fabricate an MRR for hybrid RRF -- it is genuinely absent from the artifact", () => {
    const result = buildRetrievalLabView(embeddingSummary, phaseBEvidence);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.hybridReference.mrr.available).toBe(false);
    expect(embeddingSummary.hybrid_rrf_reference.mrr).toBeUndefined();
  });

  it("lexical-only's MRR IS present in the artifact and is surfaced as available", () => {
    const result = buildRetrievalLabView(embeddingSummary, phaseBEvidence);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.lexicalReference.mrr.available).toBe(true);
    if (!result.value.lexicalReference.mrr.available) throw new Error("unreachable");
    expect(result.value.lexicalReference.mrr.value).toBeCloseTo(0.7233, 3);
  });

  it("preserves the real hybrid-retention narrative verbatim, without inventing a conclusion", () => {
    const result = buildRetrievalLabView(embeddingSummary, phaseBEvidence);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.hybridRetentionNarrative).toBe(embeddingSummary.why_hybrid_retention_recommended);
  });

  it("keeps the Phase B qualitative spot-check as a separate section from the aggregate embedding comparison", () => {
    const result = buildRetrievalLabView(embeddingSummary, phaseBEvidence);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.phaseBSpotCheck.available).toBe(true);
    if (!result.value.phaseBSpotCheck.available) throw new Error("unreachable");
    expect(result.value.phaseBSpotCheck.value.queries.length).toBe(phaseBEvidence.queries.length);
  });

  it("renders the Phase B spot-check as unavailable, not empty/fabricated, when the artifact is missing", () => {
    const result = buildRetrievalLabView(embeddingSummary, null);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.phaseBSpotCheck.available).toBe(false);
  });

  it("fails closed on an empty model-summaries artifact rather than rendering an empty tab", () => {
    const empty: EmbeddingValidationSummary = { ...embeddingSummary, model_summaries: [] };
    const result = buildRetrievalLabView(empty, phaseBEvidence);
    expect(result.available).toBe(false);
  });
});
