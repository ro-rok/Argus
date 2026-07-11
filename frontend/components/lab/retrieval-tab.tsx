"use client";

import { useMemo } from "react";
import { CardTitle, MetaLabel, Body, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { UnavailableState } from "@/components/status/unavailable-state";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useEmbeddingValidationSummary, usePhaseBRetrievalEvidence } from "@/lib/hooks/use-showcase-comparisons";
import { buildRetrievalLabView, type RetrievalMethodRow } from "@/lib/lab/retrieval";
import { SourceAuthority } from "./source-authority";
import { EngineeringTakeaway } from "./engineering-takeaway";
import type { Maybe } from "@/lib/investigation/projection-types";

function maybeText(value: Maybe<number>, formatter: (n: number) => string): string {
  return value.available ? formatter(value.value) : "unavailable";
}

function MethodRow({ row }: { row: RetrievalMethodRow }) {
  return (
    <tr className="border-b border-border-subtle/60">
      <td className="py-2 pr-3 text-text-primary">{row.label}</td>
      <td className="py-2 pr-3 font-mono text-xs">{(row.hitAt3 * 100).toFixed(0)}%</td>
      <td className="py-2 pr-3 font-mono text-xs">{(row.recallAt3 * 100).toFixed(0)}%</td>
      <td className="py-2 pr-3 font-mono text-xs">{maybeText(row.mrr, (n) => n.toFixed(3))}</td>
      <td className="py-2 pr-3 font-mono text-xs">{maybeText(row.estimatedCostUsd, (n) => `$${n.toFixed(6)}`)}</td>
      <td className="py-2 font-mono text-xs">{row.latencyMs.toFixed(0)} ms</td>
    </tr>
  );
}

/** M10.5 Phase D: Retrieval tab -- why hybrid retrieval was retained. Two
 * distinct artifacts, never merged: the aggregate Hit@3/Recall@3/MRR
 * embedding-model comparison, and a separate qualitative per-query RRF
 * ranking spot-check. */
export function RetrievalTab() {
  const embeddingQuery = useEmbeddingValidationSummary();
  const phaseBQuery = usePhaseBRetrievalEvidence();
  const { isEngineering } = usePresentationMode();

  const labView = useMemo(() => {
    if (!embeddingQuery.data) return null;
    return buildRetrievalLabView(embeddingQuery.data, phaseBQuery.data ?? null);
  }, [embeddingQuery.data, phaseBQuery.data]);

  if (embeddingQuery.isLoading) {
    return <LoadingState label="Loading embedding-validation artifacts…" />;
  }
  if (embeddingQuery.isError) {
    return <ErrorState description="The embedding-validation summary failed to load." />;
  }
  if (!labView) {
    return <LoadingState label="Assembling retrieval view…" />;
  }
  if (!labView.available) {
    return <UnavailableState reason={labView.reason} />;
  }

  const view = labView.value;

  return (
    <div className="flex flex-col gap-10">
      <section className="flex flex-col gap-3">
        <CardTitle>Why hybrid retrieval was retained</CardTitle>
        <Body>{view.hybridRetentionNarrative}</Body>
        <Caption>{view.showcaseLabel}</Caption>
      </section>

      <section className="flex flex-col gap-3">
        <MetaLabel>Embedding-model comparison</MetaLabel>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] border-collapse text-sm">
            <thead>
              <tr className="border-b border-border-subtle text-left text-text-muted">
                <th className="py-1 pr-3 font-mono text-xs uppercase">Method</th>
                <th className="py-1 pr-3 font-mono text-xs uppercase">Hit@3</th>
                <th className="py-1 pr-3 font-mono text-xs uppercase">Recall@3</th>
                <th className="py-1 pr-3 font-mono text-xs uppercase">MRR</th>
                <th className="py-1 pr-3 font-mono text-xs uppercase">Est. cost</th>
                <th className="py-1 font-mono text-xs uppercase">Latency</th>
              </tr>
            </thead>
            <tbody>
              {view.embeddingModelRows.map((row) => (
                <MethodRow key={`${row.label}-${row.method}`} row={row} />
              ))}
              <MethodRow row={view.hybridReference} />
              <MethodRow row={view.lexicalReference} />
            </tbody>
          </table>
        </div>
        <Caption>Example semantic-failure case query: &ldquo;{view.exampleSemanticFailureQuery}&rdquo;</Caption>
        {isEngineering ? (
          <SourceAuthority
            info={{
              artifact: "showcase/model-validation/embedding_summary.json",
              contract: view.contractVersion,
              derivedFrom: "backend/evaluations/model_validation/embedding_validation_summary.json",
              availability: "Frozen, accepted",
              classification: "evaluator_result",
            }}
          />
        ) : null}
      </section>

      <section className="flex flex-col gap-4">
        <MetaLabel>Phase B retrieval spot-check</MetaLabel>
        <Body>
          A separate, qualitative per-query ranking exercise -- not the aggregate benchmark above. Each row shows the fused (hybrid) rank alongside its independent semantic
          (vector) and lexical rank, so a divergence between them is directly visible.
        </Body>
        {view.phaseBSpotCheck.available ? (
          <div className="flex flex-col gap-4">
            <Caption>
              {view.phaseBSpotCheck.value.phaseBEligibleDocuments} of {view.phaseBSpotCheck.value.totalCandidateDocuments} candidate documents are Phase B-eligible.
            </Caption>
            {view.phaseBSpotCheck.value.queries.map((query) => (
              <div key={query.query} className="flex flex-col gap-2 rounded-lg border border-border-subtle bg-surface p-4">
                <IdentifierLabel className="text-sm not-italic text-text-primary">&ldquo;{query.query}&rdquo;</IdentifierLabel>
                <Caption>{query.assessment}</Caption>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[560px] border-collapse text-sm">
                    <thead>
                      <tr className="border-b border-border-subtle text-left text-text-muted">
                        <th className="py-1 pr-3 font-mono text-xs uppercase">Fused rank</th>
                        <th className="py-1 pr-3 font-mono text-xs uppercase">Document</th>
                        <th className="py-1 pr-3 font-mono text-xs uppercase">Service / type</th>
                        <th className="py-1 pr-3 font-mono text-xs uppercase">Score</th>
                        <th className="py-1 pr-3 font-mono text-xs uppercase">Semantic rank</th>
                        <th className="py-1 font-mono text-xs uppercase">Lexical rank</th>
                      </tr>
                    </thead>
                    <tbody>
                      {query.top_k.map((entry) => (
                        <tr key={entry.doc_id} className="border-b border-border-subtle/60">
                          <td className="py-1.5 pr-3 font-mono text-xs">{entry.position}</td>
                          <td className="py-1.5 pr-3 font-mono text-xs text-text-muted">
                            {entry.doc_id}
                            {entry.is_phase_b ? <span className="ml-1 text-semantic-context">(phase-b)</span> : null}
                          </td>
                          <td className="py-1.5 pr-3 text-xs">
                            {entry.service} / {entry.source_type}
                          </td>
                          <td className="py-1.5 pr-3 font-mono text-xs">{entry.fused_score.toFixed(3)}</td>
                          <td className="py-1.5 pr-3 font-mono text-xs">{entry.vector_rank}</td>
                          <td className="py-1.5 font-mono text-xs">{entry.lexical_rank}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ))}
            {isEngineering ? (
              <SourceAuthority
                info={{
                  artifact: "showcase/retrieval/retrieval_examples.json",
                  contract: view.phaseBSpotCheck.value.contractVersion,
                  derivedFrom: "backend/evaluations/retrieval/phase_b_retrieval_evidence.json",
                  availability: "Frozen, accepted",
                  classification: "evaluator_result",
                }}
              />
            ) : null}
          </div>
        ) : (
          <UnavailableState reason={view.phaseBSpotCheck.reason} />
        )}
      </section>

      <EngineeringTakeaway>
        Hybrid RRF was retained because it delivered the strongest recall@3 in the frozen comparison, while preserving complementary lexical and semantic retrieval behavior --
        neither method alone dominates on this query set.
      </EngineeringTakeaway>
    </div>
  );
}
