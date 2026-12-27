"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { DataTable, Th } from "@/components/primitives/data-table";
import { ErrorState, LoadingState } from "@/components/primitives/states";
import { loadLibrary } from "@/lib/experiments/load";
import { ORIGIN_LABELS, type LibraryEntry, type Origin } from "@/lib/experiments/types";

const ORIGINS: Origin[] = ["recorded_real", "recorded_real_legacy", "simulated"];

/** Every published experiment, then every recorded run, never pooled across origins. */
export function ExperimentLibrary() {
  const library = useQuery({ queryKey: ["experiment-library"], queryFn: loadLibrary, staleTime: Infinity });
  const [filter, setFilter] = useState<Origin | "all">("all");

  if (library.isPending) return <LoadingState label="Loading experiments" />;
  if (library.isError) return <ErrorState title="The experiment list did not load" description={library.error.message} />;
  const shown = library.data.filter((e) => filter === "all" || e.origin === filter);

  return (
    <div className="flex min-w-0 flex-col gap-10">
      <section aria-label="Experiments" className="flex min-w-0 flex-col gap-3">
        <div role="group" aria-label="Filter by origin" className="flex flex-wrap gap-1">
          {(["all", ...ORIGINS.filter((origin) => library.data.some((e) => e.origin === origin))] as const).map((key) => (
            <button
              key={key}
              type="button"
              aria-pressed={filter === key}
              onClick={() => setFilter(key)}
              className="rounded-sm border border-rule-standard px-2.5 py-1 text-xs text-text-muted aria-pressed:bg-surface-selected aria-pressed:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
            >
              {key === "all" ? "All" : ORIGIN_LABELS[key]} ({library.data.filter((e) => key === "all" || e.origin === key).length})
            </button>
          ))}
        </div>
        <DataTable
          caption="Experiments"
          minWidth={720}
          head={[
            <Th key="id">Experiment</Th>,
            <Th key="origin">Origin</Th>,
            <Th key="alert">Alert</Th>,
            <Th key="telemetry">Telemetry</Th>,
            <Th key="runs">Runs</Th>,
          ]}
        >
          {shown.map((e) => (
            <tr key={e.id} className="border-b border-rule-quiet align-top">
              <td className="py-2 pr-3 font-mono text-xs">
                <Link href={`/experiments/${e.id}`} className="text-text-primary underline underline-offset-2">
                  {e.id}
                </Link>
              </td>
              <td className="py-2 pr-3 text-xs text-text-secondary">{ORIGIN_LABELS[e.origin]}</td>
              <td className="max-w-[28rem] py-2 pr-3 text-xs text-text-secondary">
                <span className="line-clamp-2">{e.alertText}</span>
              </td>
              <td className="py-2 pr-3 text-xs text-text-secondary">
                {e.hasLogs && e.hasMetrics ? "logs and metrics" : "readings and excerpts only"}
              </td>
              <td className="py-2 pr-3 font-mono text-xs text-text-primary">{e.diagnoses.length}</td>
            </tr>
          ))}
        </DataTable>
      </section>

      <Evaluation experiments={library.data} />
    </div>
  );
}

function Evaluation({ experiments }: { experiments: LibraryEntry[] }) {
  return (
    <section aria-label="Model evaluation" className="flex min-w-0 flex-col gap-6">
      <div>
        <h2 className="text-section-title font-medium text-text-primary">Selected runs</h2>
        <p className="mt-1 max-w-[70ch] text-sm text-text-secondary">
          Selected runs, not every attempt, so they are not a measure of accuracy. Real and simulated records are listed
          separately, and simulated telemetry is far cleaner than production.
        </p>
      </div>
      {ORIGINS.map((origin) => {
        const runs = experiments.filter((e) => e.origin === origin).flatMap((e) => e.diagnoses.map((d) => ({ e, d })));
        if (!runs.length) return null;
        return (
          <div key={origin} className="min-w-0">
            <h3 className="mb-2 text-sm font-medium text-text-primary">{ORIGIN_LABELS[origin]}</h3>
            <DataTable
              caption={`Runs, ${ORIGIN_LABELS[origin]}`}
              minWidth={760}
              head={[
                <Th key="e">Experiment</Th>,
                <Th key="r">Run</Th>,
                <Th key="m">Model</Th>,
                <Th key="c">Component named</Th>,
                <Th key="v">Claims supported</Th>,
                <Th key="$">Est. cost</Th>,
              ]}
            >
              {runs.map(({ e, d }) => (
                <tr key={`${e.id}/${d.id}`} className="border-b border-rule-quiet align-top font-mono text-xs text-text-primary">
                  <td className="py-1.5 pr-3">
                    <Link href={`/experiments/${e.id}`} className="underline underline-offset-2">{e.id}</Link>
                  </td>
                  <td className="py-1.5 pr-3">{d.id}</td>
                  <td className="py-1.5 pr-3 break-words">{d.models}</td>
                  <td className="py-1.5 pr-3">{d.rootCauseOutcome.replace(/_/g, " ")}</td>
                  <td className="py-1.5 pr-3">
                    {d.verdicts.supported ?? 0} of {Object.values(d.verdicts).reduce((a, b) => a + b, 0)}
                  </td>
                  <td className="py-1.5 pr-3">{d.costUsd === null ? "not captured" : `$${d.costUsd.toFixed(4)}`}</td>
                </tr>
              ))}
            </DataTable>
          </div>
        );
      })}
    </section>
  );
}
