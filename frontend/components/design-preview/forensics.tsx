"use client";

/** B: from a claim to the call that returned its evidence, and the lines around it. */
import { useEffect, useMemo, useState } from "react";
import { LogExplorer } from "@/components/experiments/log-explorer";
import { clock, filterLogs, indexAt, isFailureLine, type Measure } from "@/lib/experiments/analysis";
import type { Claim, Diagnosis, Experiment } from "@/lib/experiments/types";
import {
  ChainList, ClaimList, EvidenceInspector, FindingPanel, Heading, MeasurePicker, MetricLanes, Transport, markers, short,
  useExperimentPlayback,
} from "./parts";
import { PreviewShell, type Selection } from "./shell";

const TABS = ["Claims", "Evidence", "Inspector"] as const;
type Tab = (typeof TABS)[number];

/** The earliest onset of anything the run's comparisons found departing from baseline. */
export function firstAnomaly(diagnosis: Diagnosis | null): { at: string; detail: string } | null {
  let first: { at: string; detail: string } | null = null;
  for (const entry of diagnosis?.toolEvidence ?? []) {
    if (entry.tool !== "compare_service" && entry.tool !== "compare_dependency") continue;
    const result = entry.result as { service?: string; dependency?: string; signals?: Record<string, { status: string; onset?: string }> };
    for (const [signal, info] of Object.entries(result.signals ?? {})) {
      if (info.status !== "degraded" || !info.onset) continue;
      if (!first || info.onset < first.at) {
        const where = result.dependency ? `${result.service} calling ${result.dependency}` : result.service;
        first = { at: info.onset, detail: `${where}: ${signal.replace(/_/g, " ").replace(" ms", "").replace(" percent", "")}` };
      }
    }
  }
  return first;
}

/** Failing log lines per time step, with the recorded moments marked. */
function Timeline({ experiment, playhead, onSeek, anomaly }: { experiment: Experiment; playhead: number; onSeek: (i: number) => void; anomaly: { at: string; detail: string } | null }) {
  const times = experiment.metrics?.timestamps;
  const counts = useMemo(() => {
    if (!times) return [];
    const result = times.map(() => 0);
    for (const line of experiment.logs) {
      if (!isFailureLine(line)) continue;
      let index = times.findIndex((t) => t > line.timestamp);
      index = index === -1 ? times.length - 1 : Math.max(0, index - 1);
      result[index] += 1;
    }
    return result;
  }, [experiment, times]);
  if (!times) return null;
  const max = Math.max(1, ...counts);
  const all = [...markers(experiment), ...(anomaly ? [{ label: "First anomaly", index: indexAt(times, anomaly.at) ?? 0 }] : [])];
  return (
    <section aria-label="Incident timeline" className="min-w-0">
      <p className="text-xs text-text-muted">Failing log lines per {experiment.metrics!.step_seconds} seconds</p>
      <svg
        viewBox="0 0 1000 48" preserveAspectRatio="none" role="img" aria-label={`Peak ${max} failing lines in one step`}
        className="h-12 w-full cursor-crosshair touch-none border-b border-rule-standard"
        onPointerDown={(event) => {
          const box = event.currentTarget.getBoundingClientRect();
          onSeek(Math.round(((event.clientX - box.left) / Math.max(1, box.width)) * (times.length - 1)));
        }}
      >
        {counts.map((count, i) => (
          <rect key={i} x={(i / times.length) * 1000} width={1000 / times.length - 1} y={48 - (count / max) * 44} height={(count / max) * 44} className="fill-semantic-failed/70" />
        ))}
        <line x1={(playhead / Math.max(1, times.length - 1)) * 1000} x2={(playhead / Math.max(1, times.length - 1)) * 1000} y1={0} y2={48} className="stroke-text-primary" vectorEffect="non-scaling-stroke" />
      </svg>
      <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs">
        {all.sort((a, b) => a.index - b.index).map((mark) => (
          <li key={mark.label}>
            <button type="button" onClick={() => onSeek(mark.index)} className="text-text-secondary underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
              {clock(times[mark.index])} {mark.label}
            </button>
          </li>
        ))}
      </ul>
      {anomaly ? <p className="mt-1 text-xs text-text-secondary">First observable anomaly: {anomaly.detail}.</p> : null}
    </section>
  );
}

function View({ selection }: { selection: Selection }) {
  const { experiment, diagnosis, truth, run } = selection;
  const playback = useExperimentPlayback(experiment);
  const [claimField, setClaimField] = useState<string | null>(null);
  const [evidenceId, setEvidenceId] = useState<string | null>(null);
  const [service, setService] = useState("");
  const [measure, setMeasure] = useState<Measure>("error_rate");
  const [tab, setTab] = useState<Tab>("Claims");
  const claims = useMemo(() => diagnosis?.audit.claims ?? [], [diagnosis]);
  const claim = claims.find((c) => c.field === claimField) ?? null;
  const anomaly = firstAnomaly(diagnosis);

  const choose = (next: Claim) => {
    setClaimField(next.field);
    setEvidenceId(next.evidence[0]?.evidence_id ?? null);
    const named = next.value?.match(/[a-z-]+-service|gateway/g);
    const services = new Set(experiment.logs.map((l) => l.service));
    setService(named?.length === 1 && services.has(named[0]) ? named[0] : "");
  };

  // J and K step through the claims, as in a review queue.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.target instanceof HTMLElement && ["INPUT", "SELECT", "TEXTAREA"].includes(event.target.tagName)) return;
      if ((event.key !== "j" && event.key !== "k") || event.metaKey || event.ctrlKey || !claims.length) return;
      const at = claims.findIndex((c) => c.field === claimField);
      choose(claims[Math.min(claims.length - 1, Math.max(0, at + (event.key === "j" ? 1 : -1)))]);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const time = experiment.metrics?.timestamps[playback.playhead] ?? null;
  const column = (name: Tab) => (tab === name ? "flex" : "hidden lg:flex");
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <header className="flex flex-col gap-1">
        <h1 className="text-xl font-semibold text-text-primary">Forensics: {experiment.alert.service}</h1>
        <p className="max-w-[80ch] text-sm break-words text-text-secondary">{experiment.alert.alert_text}</p>
      </header>
      <Timeline experiment={experiment} playhead={playback.playhead} onSeek={playback.seek} anomaly={anomaly} />
      <Transport experiment={experiment} playback={playback} />
      <div role="group" aria-label="Panel" className="flex gap-1 lg:hidden">
        {TABS.map((name) => (
          <button key={name} type="button" aria-pressed={tab === name} onClick={() => setTab(name)} className="flex-1 rounded-sm border border-rule-standard py-1.5 text-xs text-text-muted aria-pressed:bg-surface-selected aria-pressed:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
            {name}
          </button>
        ))}
      </div>
      <div className="grid min-w-0 gap-4 lg:grid-cols-[minmax(0,28fr)_minmax(0,44fr)_minmax(0,28fr)]">
        <div className={`${column("Claims")} min-w-0 flex-col gap-3`}>
          <Heading>Claims · J and K to step</Heading>
          <FindingPanel selection={selection} truth={truth} compact />
          {diagnosis ? <ClaimList claims={claims} selected={claimField} onSelect={choose} /> : null}
        </div>
        <div className={`${column("Evidence")} min-w-0 flex-col gap-3`}>
          <Heading>{claim ? `Telemetry around: ${claim.value ?? claim.field}` : "Telemetry"}</Heading>
          <MeasurePicker measure={measure} onChange={setMeasure} />
          <MetricLanes experiment={experiment} measure={measure} playhead={playback.playhead} onSeek={playback.seek} />
          {experiment.logs.length ? (
            <LogExplorer logs={experiment.logs} service={service} onService={setService} until={time} />
          ) : (
            <p className="text-sm text-text-muted">No timestamped log lines were recorded. {experiment.manifest.telemetry.logs?.reason}</p>
          )}
          <p className="text-xs text-text-muted" role="status">
            {filterLogs(experiment.logs, { service, text: "", failuresOnly: true, until: time }).length} failing lines up to this moment
            {service ? ` for ${service}` : ""}.
          </p>
        </div>
        <aside className={`${column("Inspector")} min-w-0 flex-col gap-3 self-start rounded-lg border border-rule-standard bg-surface-inspector p-3`}>
          <Heading>Request and response</Heading>
          {diagnosis ? (
            <>
              {claim ? (
                <div className="flex flex-col gap-1">
                  <p className="text-xs text-text-secondary">{claim.reason}</p>
                  <div className="flex flex-wrap gap-1">
                    {claim.evidence.map((e) => (
                      <button key={`${e.evidence_id}-${e.relationship}`} type="button" aria-pressed={evidenceId === e.evidence_id} onClick={() => setEvidenceId(e.evidence_id)} className="rounded-sm border border-rule-standard px-1.5 py-0.5 font-mono text-xs text-text-secondary aria-pressed:bg-surface-selected aria-pressed:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
                        {e.relationship}: {short(e.evidence_id)}
                      </button>
                    ))}
                  </div>
                </div>
              ) : null}
              <EvidenceInspector diagnosis={diagnosis} evidenceId={evidenceId} />
              {run?.outcome ? (
                <details>
                  <summary className="cursor-pointer text-xs text-text-primary">Causal chain and limits</summary>
                  <div className="mt-2"><ChainList links={run.outcome.links} onSelect={setEvidenceId} /></div>
                  {run.outcome.recommended_observations.length ? (
                    <ul className="mt-2 list-disc pl-4 text-xs text-text-secondary">
                      {run.outcome.recommended_observations.map((item) => <li key={item}>{item}</li>)}
                    </ul>
                  ) : null}
                </details>
              ) : null}
              <details>
                <summary className="cursor-pointer text-xs text-text-primary">Investigation steps ({diagnosis.timeline.length})</summary>
                <ol className="mt-1 border-t border-rule-quiet">
                  {diagnosis.timeline.map((step, i) => (
                    <li key={i} className="grid grid-cols-[3.5rem_minmax(0,1fr)] gap-2 border-b border-rule-quiet py-0.5 text-xs">
                      <span className="font-mono text-text-muted">{step.offsetSeconds === null ? "" : `+${step.offsetSeconds.toFixed(1)} s`}</span>
                      <span className="min-w-0 break-words text-text-secondary">
                        {step.label}
                        {step.detail ? ` · ${step.detail}` : ""}
                      </span>
                    </li>
                  ))}
                </ol>
              </details>
              <details>
                <summary className="cursor-pointer text-xs text-text-primary">All {diagnosis.toolEvidence.length} calls</summary>
                <ol className="mt-1">
                  {diagnosis.toolEvidence.map((e) => (
                    <li key={e.evidence_id}>
                      <button type="button" onClick={() => setEvidenceId(e.evidence_id)} aria-pressed={evidenceId === e.evidence_id} className="w-full py-0.5 text-left font-mono text-xs break-words text-text-secondary hover:bg-surface-hover aria-pressed:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
                        {e.tool}({Object.values(e.args).join(", ")})
                      </button>
                    </li>
                  ))}
                </ol>
              </details>
            </>
          ) : (
            <p className="text-sm text-text-muted">No investigation is published for this experiment.</p>
          )}
        </aside>
      </div>
    </div>
  );
}

export function Forensics() {
  return <PreviewShell design="forensics">{(selection) => <View selection={selection} />}</PreviewShell>;
}
