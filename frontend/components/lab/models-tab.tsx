"use client";

import { useMemo } from "react";
import { CardTitle, MetaLabel, Body, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { UnavailableState } from "@/components/status/unavailable-state";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { useM96ShadowComparisonByIncident, useM96ShadowSummary, useModelValidationSummary } from "@/lib/hooks/use-showcase-comparisons";
import { buildModelsLabView, type ModelRoleSummaryRow, type PerIncidentModelComparison } from "@/lib/lab/models";
import type { ModelComparisonRow, ModelComparisonSummary } from "@/lib/investigation/comparison-types";
import { SourceAuthority } from "./source-authority";
import { EngineeringTakeaway } from "./engineering-takeaway";

function rate(value: number | null): string {
  return value === null ? "not assessed" : `${(value * 100).toFixed(0)}%`;
}
function ms(value: number | null): string {
  return value === null ? "not assessed" : `${value.toFixed(0)} ms`;
}

function RoleSummaryTable({ roles }: { roles: ModelRoleSummaryRow[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] border-collapse text-sm">
        <thead>
          <tr className="border-b border-border-subtle text-left text-text-muted">
            <th className="py-1 pr-3 font-mono text-xs uppercase">Role</th>
            <th className="py-1 pr-3 font-mono text-xs uppercase">Model</th>
            <th className="py-1 pr-3 font-mono text-xs uppercase">Cases</th>
            <th className="py-1 pr-3 font-mono text-xs uppercase">Evidence-ref valid</th>
            <th className="py-1 pr-3 font-mono text-xs uppercase">All-dims correct</th>
            <th className="py-1 font-mono text-xs uppercase">Mean latency</th>
          </tr>
        </thead>
        <tbody>
          {roles.map((role) => (
            <tr key={`${role.modelId}-${role.requestedRole}`} className="border-b border-border-subtle/60">
              <td className="py-2 pr-3 text-text-primary">{role.roleLabel}</td>
              <td className="py-2 pr-3 font-mono text-xs text-text-muted">{role.modelId}</td>
              <td className="py-2 pr-3 font-mono text-xs">
                {role.casesAvailable}/{role.casesTotal}
                {role.casesSkipped > 0 ? <span className="text-text-muted"> ({role.casesSkipped} skipped)</span> : null}
              </td>
              <td className="py-2 pr-3 font-mono text-xs">{rate(role.evidenceReferenceValidRate)}</td>
              <td className="py-2 pr-3 font-mono text-xs">{rate(role.allDimensionsCorrectRate)}</td>
              <td className="py-2 font-mono text-xs">{ms(role.meanLatencyMs)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function PerIncidentTable({ comparison }: { comparison: PerIncidentModelComparison }) {
  const { isEngineering } = usePresentationMode();
  return (
    <div className="flex flex-col gap-3 rounded-lg border border-border-subtle bg-surface p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <MetaLabel>{comparison.incidentId}</MetaLabel>
        {isEngineering ? <IdentifierLabel>{comparison.contractVersion}</IdentifierLabel> : null}
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px] border-collapse text-sm">
          <thead>
            <tr className="border-b border-border-subtle text-left text-text-muted">
              <th className="py-1 pr-3 font-mono text-xs uppercase">Role</th>
              <th className="py-1 pr-3 font-mono text-xs uppercase">Root cause</th>
              <th className="py-1 pr-3 font-mono text-xs uppercase">Failure mechanism</th>
              <th className="py-1 pr-3 font-mono text-xs uppercase">All dims correct</th>
              <th className="py-1 pr-3 font-mono text-xs uppercase">Evidence-ref valid</th>
              <th className="py-1 font-mono text-xs uppercase">Latency</th>
            </tr>
          </thead>
          <tbody>
            {comparison.rows.map((row) => (
              <tr key={`${comparison.incidentId}-${row.modelId}-${row.requestedRole}`} className="border-b border-border-subtle/60 align-top">
                <td className="py-2 pr-3 text-text-primary">{row.roleLabel}</td>
                <td className="max-w-[14rem] py-2 pr-3 text-text-secondary">{row.rootCauseComponent ?? "—"}</td>
                <td className="max-w-sm py-2 pr-3 text-text-secondary">{row.failureMechanism ?? "—"}</td>
                <td className="py-2 pr-3">
                  {row.allDimensionsCorrect === null ? (
                    <span className="text-text-muted">not assessed</span>
                  ) : (
                    <StatusBadge status={row.allDimensionsCorrect ? "supported" : "failed"} label={row.allDimensionsCorrect ? "Correct" : "Incorrect"} />
                  )}
                  {row.dimensionScores && isEngineering ? (
                    <div className="mt-1 flex flex-wrap gap-1">
                      {Object.entries(row.dimensionScores).map(([dim, correct]) => (
                        <span key={dim} className={correct ? "font-mono text-[0.6rem] text-semantic-supported" : "font-mono text-[0.6rem] text-semantic-failed"}>
                          {dim.replace("_correct", "")}
                        </span>
                      ))}
                    </div>
                  ) : null}
                </td>
                <td className="py-2 pr-3">
                  {row.evidenceReferenceValid === null ? (
                    <span className="text-text-muted">not assessed</span>
                  ) : (
                    <StatusBadge status={row.evidenceReferenceValid ? "supported" : "failed"} label={row.evidenceReferenceValid ? "Valid" : "Invalid"} />
                  )}
                  {!row.evidenceReferenceValid && row.invalidEvidenceIds.length > 0 ? (
                    <Caption className="mt-1 max-w-[12rem]">unqualified: {row.invalidEvidenceIds.slice(0, 3).join(", ")}{row.invalidEvidenceIds.length > 3 ? "…" : ""}</Caption>
                  ) : null}
                </td>
                <td className="py-2 font-mono text-xs">{ms(row.latencyMs)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {isEngineering ? <SourceAuthority info={{ artifact: "showcase model-comparison data", contract: comparison.contractVersion, availability: "Frozen, accepted", classification: "evaluator_result" }} /> : null}
    </div>
  );
}

/** M10.5 Phase C: Models tab -- same bounded evidence, different models,
 * shown side by side. Never a leaderboard: no composite/ranked score is
 * ever computed here. */
export function ModelsTab() {
  const m93Query = useModelValidationSummary();
  const m96Query = useM96ShadowSummary();
  const m96ComparisonQuery = useM96ShadowComparisonByIncident();
  const { replayQuery: inc003ReplayQuery } = useShowcaseIncident("REAL-INC-003");

  const labView = useMemo(() => {
    if (!m93Query.data) return null;
    const summary = inc003ReplayQuery.data?.model_comparison_summary as unknown as ModelComparisonSummary | null | undefined;
    const rows: ModelComparisonRow[] | null = summary?.rows ?? null;
    return buildModelsLabView(m93Query.data, m96Query.data ?? null, rows, m96ComparisonQuery.data ?? null);
  }, [m93Query.data, m96Query.data, m96ComparisonQuery.data, inc003ReplayQuery.data]);

  if (m93Query.isLoading) {
    return <LoadingState label="Loading model-validation artifacts…" />;
  }
  if (m93Query.isError) {
    return <ErrorState description="The model-validation summary failed to load." />;
  }
  if (!labView) {
    return <LoadingState label="Assembling models view…" />;
  }
  if (!labView.available) {
    return <UnavailableState reason={labView.reason} />;
  }

  const { m93RoleSummary, m96ShadowRoleSummary, perIncident } = labView.value;

  return (
    <div className="flex flex-col gap-10">
      <section className="flex flex-col gap-3">
        <CardTitle>Same evidence. Different models.</CardTitle>
        <Body>
          Llama 3.3 70B is ARGUS&apos;s production investigator. gpt-oss-120b is run experimentally on the identical bounded evidence set for comparison. GPT-5.5 is never a
          live investigator -- it appears only in a shadow model-validation role and as the ARGUS_CAUSAL_GROUNDING_V3 semantic judge. {m93RoleSummary.shadowLabel}
        </Body>
      </section>

      <section className="flex flex-col gap-3">
        <MetaLabel>M9.3 role summary &middot; {m93RoleSummary.totalCasesPerModel} cases per model</MetaLabel>
        <RoleSummaryTable roles={m93RoleSummary.roles} />
      </section>

      {m96ShadowRoleSummary.available ? (
        <section className="flex flex-col gap-3">
          <MetaLabel>M9.6 shadow role summary &middot; {m96ShadowRoleSummary.value.totalCasesPerModel} cases per model (REAL-INC-004/005 only)</MetaLabel>
          <Caption>{m96ShadowRoleSummary.value.note}</Caption>
          <RoleSummaryTable roles={m96ShadowRoleSummary.value.roles} />
        </section>
      ) : (
        <UnavailableState reason={m96ShadowRoleSummary.reason} />
      )}

      <section className="flex flex-col gap-4">
        <MetaLabel>Per-incident comparison</MetaLabel>
        {perIncident.length === 0 ? (
          <UnavailableState reason="No per-incident model-comparison data was available." />
        ) : (
          perIncident.map((comparison) => <PerIncidentTable key={comparison.incidentId} comparison={comparison} />)
        )}
      </section>

      <EngineeringTakeaway>
        Model quality cannot be reduced to one leaderboard score. Different models fail differently on the same bounded evidence -- including citation validity, individual
        causal dimensions, and mechanism identification -- so no single number here is presented as a winner.
      </EngineeringTakeaway>
    </div>
  );
}
