"use client";

/**
 * The frame every design preview shares: which design, which experiment and
 * which run, all kept in the URL so switching design keeps the selection.
 */
import { Suspense, useMemo, useState, type ReactNode } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { EmptyState, ErrorState, LoadingState } from "@/components/primitives/states";
import { PageContainer } from "@/components/shell/page-container";
import { Button } from "@/components/ui/button";
import { loadRun } from "@/lib/design-preview/data";
import { DESIGNS, type DesignId } from "@/lib/design-preview/designs";
import type { RunRecord } from "@/lib/design-preview/outcome";
import { loadDiagnosis, loadExperiment, loadGroundTruth, loadLibrary } from "@/lib/experiments/load";
import type { Diagnosis, DiagnosisSummary, Experiment, GroundTruth, LibraryEntry } from "@/lib/experiments/types";
import { cn } from "@/lib/utils";

export const PREFERRED_EXPERIMENT = "exp-20261223-4100811c";
const FIELD =
  "min-w-0 max-w-full rounded-sm border border-rule-standard bg-surface-field px-2 py-1 font-mono text-xs text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring";

export interface Selection {
  library: LibraryEntry[];
  entry: LibraryEntry;
  experiment: Experiment;
  summaries: DiagnosisSummary[];
  summary: DiagnosisSummary | null;
  diagnosis: Diagnosis | null;
  run: RunRecord | null;
  runPending: boolean;
  runError: string | null;
  truth: GroundTruth | null;
}

/** The newest run that could abstain, otherwise the newest run. */
export function defaultRun(summaries: DiagnosisSummary[]): string {
  return (summaries.filter((s) => s.id.startsWith("b-")).at(-1) ?? summaries.at(-1))?.id ?? "";
}

export function DesignNav({ active, query }: { active: DesignId | null; query: string }) {
  return (
    <nav aria-label="Design previews" className="flex flex-wrap gap-1">
      {DESIGNS.map((design) => (
        <Link
          key={design.id}
          href={`/design-preview/${design.id}${query}`}
          aria-current={active === design.id ? "page" : undefined}
          className="rounded-sm border border-rule-standard px-2.5 py-1 text-xs text-text-secondary hover:bg-surface-hover aria-[current=page]:bg-surface-selected aria-[current=page]:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
        >
          {design.name}
        </Link>
      ))}
    </nav>
  );
}

interface FrameProps {
  design: DesignId;
  /** Served as the homepage: no preview banner, and the selection stays on "/". */
  home?: boolean;
  children: (selection: Selection) => ReactNode;
}

function Frame({ design, home = false, children }: FrameProps) {
  const router = useRouter();
  const params = useSearchParams();
  const library = useQuery({ queryKey: ["experiment-library"], queryFn: loadLibrary, staleTime: Infinity });
  const experimentId =
    params.get("experiment") ??
    (library.data?.find((e) => e.id === PREFERRED_EXPERIMENT) ?? library.data?.[0])?.id ??
    "";
  const entry = library.data?.find((e) => e.id === experimentId);
  const summaries = useMemo(() => entry?.diagnoses ?? [], [entry]);
  const asked = params.get("run");
  const runId = summaries.some((s) => s.id === asked) ? asked! : defaultRun(summaries);
  const summary = summaries.find((s) => s.id === runId) ?? null;

  const experiment = useQuery({
    queryKey: ["experiment", experimentId],
    queryFn: () => loadExperiment(experimentId),
    enabled: Boolean(entry),
    staleTime: Infinity,
  });
  const diagnosis = useQuery({
    queryKey: ["experiment-diagnosis", experimentId, runId],
    queryFn: () => loadDiagnosis(experimentId, runId, { semantic: summary!.hasSemantic, judgeRequest: false }),
    enabled: Boolean(summary),
    staleTime: Infinity,
  });
  const run = useQuery({
    queryKey: ["experiment-run", experimentId, runId],
    queryFn: () => loadRun(experimentId, runId),
    enabled: Boolean(summary),
    staleTime: Infinity,
  });
  // Kept per experiment, so changing experiment never carries an answer over.
  const [revealed, setRevealed] = useState<Record<string, GroundTruth>>({});
  const [revealFailed, setRevealFailed] = useState(false);
  const truth = revealed[experimentId] ?? null;

  const select = (next: { experiment?: string; run?: string }) => {
    const query = new URLSearchParams(params.toString());
    if (next.experiment) {
      query.set("experiment", next.experiment);
      query.delete("run");
    }
    if (next.run) query.set("run", next.run);
    router.replace(`${home ? "/" : `/design-preview/${design}`}?${query}`, { scroll: false });
  };

  const query = params.size ? `?${params}` : "";

  return (
    <PageContainer size="wide">
      <div className="flex min-w-0 flex-col gap-4 py-6">
        <div className="flex flex-col gap-3 border-b border-rule-standard pb-3">
          {home ? null : (
            <>
              <p className="text-xs text-text-muted">
                <Link href="/design-preview" className="underline underline-offset-2">Design preview</Link>
                {" · "}
                {design === "showcase" ? "this design is the homepage" : "a proposal, not the current default"}
              </p>
              <DesignNav active={design} query={query} />
            </>
          )}
          {/* The sandbox generates its own data unless asked for a recorded experiment. */}
          {design !== "workbench" && (design !== "sandbox" || params.get("source") === "recorded") && library.data ? (
            <div className="flex min-w-0 flex-wrap items-center gap-3">
              <label className="flex min-w-0 items-center gap-1.5 text-xs text-text-muted">
                Experiment
                <select value={experimentId} onChange={(e) => select({ experiment: e.target.value })} className={FIELD}>
                  {library.data.map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.id}
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex items-center gap-1.5 text-xs text-text-muted">
                Recorded run
                <select value={runId} onChange={(e) => select({ run: e.target.value })} disabled={!summaries.length} className={FIELD}>
                  {summaries.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.id}
                    </option>
                  ))}
                </select>
              </label>
              {entry ? <OriginBadge simulated={entry.origin === "simulated"} /> : null}
              {truth ? (
                <span className="border-l-2 border-semantic-human pl-2 text-xs text-text-primary">
                  Ground truth: {truth.expected_root_cause_component ?? "no fault"}
                </span>
              ) : (
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!entry}
                  onClick={() => {
                    setRevealFailed(false);
                    loadGroundTruth(experimentId).then(
                      (loaded) => setRevealed((all) => ({ ...all, [experimentId]: loaded })),
                      () => setRevealFailed(true),
                    );
                  }}
                >
                  Reveal ground truth
                </Button>
              )}
              {revealFailed ? <span role="alert" className="text-xs text-semantic-failed">Ground truth did not load.</span> : null}
            </div>
          ) : null}
        </div>

        {library.isPending ? <LoadingState label="Loading recorded experiments" /> : null}
        {library.isError ? <ErrorState title="The experiment list did not load" description={library.error.message} /> : null}
        {library.data && !library.data.length ? (
          <EmptyState title="No experiment is published" description="Run scripts/sync-experiments.mjs to publish some." />
        ) : null}
        {library.data?.length && !entry ? (
          <EmptyState title="That experiment is not published" description={`Nothing is called ${experimentId}. Choose one above.`} />
        ) : null}
        {experiment.isError ? <ErrorState title="This experiment did not load" description={experiment.error.message} /> : null}
        {entry && experiment.isPending ? <LoadingState label="Loading experiment" /> : null}
        {entry && experiment.data && library.data ? (
          <div key={experimentId} className="min-w-0">
            {children({
              library: library.data,
              entry,
              experiment: experiment.data,
              summaries,
              summary,
              diagnosis: diagnosis.data ?? null,
              run: run.data ?? null,
              runPending: Boolean(summary) && (diagnosis.isPending || run.isPending),
              runError: (diagnosis.error ?? run.error)?.message ?? null,
              truth,
            })}
          </div>
        ) : null}
      </div>
    </PageContainer>
  );
}

export function OriginBadge({ simulated }: { simulated: boolean }) {
  return (
    <span className={cn("border px-2 py-0.5 text-xs text-text-primary", simulated ? "border-semantic-insufficient font-medium" : "border-rule-standard")}>
      {simulated ? "SIMULATED telemetry" : "Real capture"}
    </span>
  );
}

export function PreviewShell(props: FrameProps) {
  return (
    <Suspense fallback={<LoadingState label="Loading recorded experiments" />}>
      <Frame {...props} />
    </Suspense>
  );
}
