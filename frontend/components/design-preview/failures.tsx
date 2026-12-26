"use client";

/** Where investigations went wrong or rightly held back, from stored records. */
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { VerdictMark, fieldLabel } from "@/components/experiments/verdict";
import { ErrorState, LoadingState } from "@/components/primitives/states";
import { PageTitle } from "@/components/primitives/typography";
import { PageContainer } from "@/components/shell/page-container";
import type { Verdict } from "@/lib/experiments/types";

interface Example {
  source: "experiments" | "heldout";
  experiment: string;
  run: string;
  model: string | null;
  expected: string | null;
  asserted: string | null;
  outcomeLabel: string | null;
  claims: { field: string; value: string | null; verdict: Verdict; reason: string; cited: string[] }[];
  emptyLogSearches: { evidence_id: string; args: Record<string, unknown> }[];
  contamination: string | null;
}
type Era = "gated" | "earlier";
export interface Failures {
  policy: string;
  searched: Record<Era, number>;
  categories: { id: string; title: string; rule: string; eras: Record<Era, { matched: number; example: Example | null }> }[];
}

const ERA_LABELS: Record<Era, string> = { gated: "Current: evidence-gated", earlier: "Earlier investigation" };

async function loadFailures(): Promise<Failures> {
  const response = await fetch("/evaluations/failures.json");
  if (!response.ok) throw new Error(`Request failed (${response.status}).`);
  return response.json() as Promise<Failures>;
}

function RunRecordCard({ example, category }: { example: Example; category: string }) {
  return (
    <div className="mt-2 flex min-w-0 flex-col gap-2 text-xs">
      <p className="font-mono break-words text-text-muted">
        {example.experiment} · {example.run}
        {example.model ? ` · ${example.model}` : ""}
      </p>
      <p className="text-text-primary">
        Named: {example.asserted ?? "no cause"}. Truth: {example.expected ?? "no fault"}.
        {example.outcomeLabel ? ` Reported as: ${example.outcomeLabel}.` : ""}
      </p>
      {category === "contaminated" && example.contamination ? (
        <p className="border-l-2 border-semantic-insufficient pl-2 text-text-secondary">{example.contamination}</p>
      ) : null}
      {category === "empty-search"
        ? example.emptyLogSearches.slice(0, 2).map((search) => (
            <p key={search.evidence_id} className="font-mono break-words text-text-secondary">
              search_logs({Object.values(search.args).join(", ")}) returned nothing
            </p>
          ))
        : null}
      <details>
        <summary className="cursor-pointer text-text-primary">{example.claims.length} claims and their verdicts</summary>
        <ul className="mt-1 border-t border-rule-quiet">
          {example.claims.map((claim) => (
            <li key={claim.field} className="border-b border-rule-quiet py-1">
              <span className="flex flex-wrap justify-between gap-2">
                <span className="text-text-muted">{fieldLabel(claim.field)}</span>
                <VerdictMark verdict={claim.verdict} />
              </span>
              <span className="block break-words text-text-primary">{claim.value ?? "Not stated"}</span>
              <span className="block text-text-secondary">{claim.reason}</span>
            </li>
          ))}
        </ul>
      </details>
      {example.source === "experiments" ? null : (
        <p className="text-text-muted">A held-out case on simulated telemetry. Its files are in the repository.</p>
      )}
    </div>
  );
}

export function FailedInvestigations() {
  const query = useQuery({ queryKey: ["failed-investigations"], queryFn: loadFailures, staleTime: Infinity });
  return (
    <PageContainer size="wide">
      <div className="flex min-w-0 flex-col gap-5 py-8">
        <p className="text-xs text-text-muted">
          <Link href="/design-preview" className="underline underline-offset-2">Design preview</Link>
        </p>
        <PageTitle>Failed investigations</PageTitle>
        {query.isPending ? <LoadingState label="Loading records" /> : null}
        {query.isError ? <ErrorState title="The records did not load" description={query.error.message} /> : null}
        {query.data ? (
          <>
            <p className="max-w-[80ch] text-sm text-text-secondary">
              {query.data.policy} Searched: {query.data.searched.gated} current and {query.data.searched.earlier} earlier runs.
              The two sets cover different experiments and models, so their counts are not a comparison; the workbench is.
            </p>
            {query.data.categories.map((category) => (
              <section key={category.id} aria-label={category.title} className="border-t border-rule-standard pt-3">
                <h2 className="text-sm font-medium text-text-primary">{category.title}</h2>
                <p className="max-w-[80ch] text-xs text-text-muted">{category.rule}</p>
                <div className="mt-2 grid min-w-0 gap-4 md:grid-cols-2">
                  {(Object.keys(ERA_LABELS) as Era[]).map((era) => {
                    const { matched, example } = category.eras[era];
                    return (
                      <div key={era} className="min-w-0 rounded-lg border border-rule-standard bg-surface-field p-3">
                        <h3 className="text-xs text-text-secondary">
                          {ERA_LABELS[era]}: {matched} of {query.data.searched[era]} runs
                        </h3>
                        {example ? (
                          <RunRecordCard example={example} category={category.id} />
                        ) : (
                          <p className="mt-2 text-xs text-text-muted">Not observed in the stored runs.</p>
                        )}
                      </div>
                    );
                  })}
                </div>
              </section>
            ))}
          </>
        ) : null}
      </div>
    </PageContainer>
  );
}
