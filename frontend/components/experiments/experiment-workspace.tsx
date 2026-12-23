"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { RouteViewSwitcher } from "@/components/primitives/route-view-switcher";
import { EmptyState, ErrorState, LoadingState } from "@/components/primitives/states";
import { PageTitle } from "@/components/primitives/typography";
import { loadDiagnosis, loadExperiment, loadGroundTruth, loadLibrary } from "@/lib/experiments/load";
import { ORIGIN_LABELS, type DiagnosisSummary, type GroundTruth } from "@/lib/experiments/types";
import { CompareView } from "./compare-view";
import { DebuggerView } from "./debugger-view";
import { GroundTruthReveal } from "./ground-truth";
import { Overview } from "./overview";
import { TelemetryView } from "./telemetry-view";

const VIEWS = [
  { id: "telemetry", label: "Telemetry" },
  { id: "investigation", label: "Investigation" },
  { id: "compare", label: "Compare runs" },
  { id: "record", label: "Record" },
] as const;
type View = (typeof VIEWS)[number]["id"];

export function ExperimentWorkspace({ experimentId }: { experimentId: string }) {
  const experiment = useQuery({ queryKey: ["experiment", experimentId], queryFn: () => loadExperiment(experimentId), staleTime: Infinity });
  const library = useQuery({ queryKey: ["experiment-library"], queryFn: loadLibrary, staleTime: Infinity });
  const [view, setView] = useState<View>("telemetry");
  const [truth, setTruth] = useState<GroundTruth | null>(null);

  if (experiment.isPending || library.isPending) return <LoadingState label="Loading experiment" />;
  if (experiment.isError || library.isError) {
    return (
      <ErrorState
        title="This experiment did not load"
        description={(experiment.error ?? library.error)?.message ?? "Unknown error."}
        action={<Link className="text-sm underline" href="/experiments">All experiments</Link>}
      />
    );
  }

  const { manifest, alert } = experiment.data;
  const summaries = library.data.find((e) => e.id === experimentId)?.diagnoses ?? [];

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <header className="flex flex-col gap-3">
        <p className="text-xs text-text-muted">
          <Link href="/experiments" className="underline underline-offset-2">Experiments</Link>
          {" / "}
          <span className="font-mono">{experimentId}</span>
        </p>
        <PageTitle>{alert.service} alert</PageTitle>
        <p className="max-w-[70ch] text-sm break-words text-text-secondary">{alert.alert_text}</p>
        <p
          className={
            manifest.origin === "simulated"
              ? "self-start border border-semantic-insufficient px-2 py-0.5 text-xs font-medium text-text-primary"
              : "self-start border border-rule-standard px-2 py-0.5 text-xs text-text-secondary"
          }
        >
          {manifest.origin === "simulated" ? "SIMULATED: generated telemetry, not from a running system" : ORIGIN_LABELS[manifest.origin]}
        </p>
        <GroundTruthReveal truth={truth} load={() => loadGroundTruth(experimentId)} onReveal={setTruth} />
      </header>

      <RouteViewSwitcher label="Experiment views" idPrefix="experiment" views={VIEWS} activeView={view} onSelect={setView}>
        {view === "telemetry" ? <TelemetryView experiment={experiment.data} /> : null}
        {view === "record" ? <Overview experiment={experiment.data} /> : null}
        {view === "investigation" ? (
          <Investigations experimentId={experimentId} summaries={summaries} incidentId={alert.incident_id} truth={truth} />
        ) : null}
        {view === "compare" ? (
          summaries.length ? (
            <CompareView experimentId={experimentId} summaries={summaries} revealed={truth !== null} />
          ) : (
            <NoRuns experimentId={experimentId} />
          )
        ) : null}
      </RouteViewSwitcher>
    </div>
  );
}

function NoRuns({ experimentId }: { experimentId: string }) {
  return (
    <EmptyState
      title="No investigation has been recorded for this experiment"
      description={`Run one locally: python -m argus_lab diagnose ../experiments/${experimentId} my-run`}
    />
  );
}

function Investigations({
  experimentId,
  summaries,
  incidentId,
  truth,
}: {
  experimentId: string;
  summaries: DiagnosisSummary[];
  incidentId: string;
  truth: GroundTruth | null;
}) {
  const [chosen, setChosen] = useState<string>(summaries.at(-1)?.id ?? "");
  const summary = summaries.find((s) => s.id === chosen) ?? summaries.at(-1);
  const diagnosis = useQuery({
    queryKey: ["experiment-diagnosis", experimentId, chosen],
    queryFn: () => loadDiagnosis(experimentId, chosen, { semantic: summary!.hasSemantic, judgeRequest: summary!.hasJudgeRequest }),
    enabled: Boolean(summary),
    staleTime: Infinity,
  });

  if (!summary) return <NoRuns experimentId={experimentId} />;
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <label className="flex flex-wrap items-center gap-2 text-xs text-text-muted">
        Recorded run
        <select
          value={chosen}
          onChange={(e) => setChosen(e.target.value)}
          className="rounded-sm border border-rule-standard bg-surface-field px-2 py-1 font-mono text-xs text-text-primary"
        >
          {summaries.map((s) => (
            <option key={s.id} value={s.id}>
              {s.id}
            </option>
          ))}
        </select>
      </label>
      {diagnosis.isPending ? <LoadingState label="Loading run" /> : null}
      {diagnosis.isError ? <ErrorState title="This run did not load" description={diagnosis.error.message} /> : null}
      {diagnosis.data ? (
        <DebuggerView key={chosen} diagnosis={diagnosis.data} summary={summary} incidentId={incidentId} truth={truth} />
      ) : null}
    </div>
  );
}
