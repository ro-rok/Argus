"use client";

/** Pieces shared by the designs. No design owns data or logic of its own. */
import { Pause, Play } from "lucide-react";
import { VerdictMark, fieldLabel } from "@/components/experiments/verdict";
import { EmptyState, ErrorState, LoadingState } from "@/components/primitives/states";
import { Button } from "@/components/ui/button";
import { HEALTH_LABELS, serviceHealth, type ServiceHealth } from "@/lib/design-preview/health";
import { findingOf, type ChainLink, type Tone } from "@/lib/design-preview/outcome";
import { SPEEDS, usePlayback } from "@/lib/design-preview/playback";
import { MEASURE_LABELS, clock, faultWindow, indexAt, measureSeries, seriesFor, type Measure } from "@/lib/experiments/analysis";
import type { Claim, Diagnosis, Experiment, GroundTruth } from "@/lib/experiments/types";
import { cn } from "@/lib/utils";
import type { Selection } from "./shell";

export const TONE_RULE: Record<Tone, string> = {
  supported: "border-semantic-supported",
  insufficient: "border-semantic-insufficient",
  failed: "border-semantic-failed",
  unavailable: "border-semantic-unavailable",
};
const HEALTH_TONE: Record<ServiceHealth["state"], Tone> = {
  failing: "failed",
  slow: "insufficient",
  saturated: "insufficient",
  ok: "supported",
  no_data: "unavailable",
};

export const short = (id: string) => (id.startsWith("retrieval:") ? `runbook ${id.slice(-6)}` : id.split(":").slice(-2).join(" "));

export const Heading = ({ children }: { children: React.ReactNode }) => (
  <h2 className="text-xs font-medium tracking-wide text-text-muted uppercase">{children}</h2>
);

/** Marks for the map: what the run named and, once revealed, what was injected. */
export function mapMarks(selection: Selection): Record<string, string> {
  const marks: Record<string, string> = {};
  const { diagnosis, run, truth } = selection;
  if (diagnosis && run) {
    const component = findingOf(run, diagnosis).component;
    const named = component?.match(/[a-z-]+-service|gateway/)?.[0];
    if (named) marks[named] = "AI's answer";
  }
  const actual = truth?.expected_root_cause_component;
  if (actual) marks[actual] = marks[actual] ? "AI's answer and truth" : "true cause";
  return marks;
}

export function RunState({ selection, children }: { selection: Selection; children: (diagnosis: Diagnosis) => React.ReactNode }) {
  if (selection.runError) return <ErrorState title="This run did not load" description={selection.runError} />;
  if (selection.runPending) return <LoadingState label="Loading run" />;
  if (!selection.summary || !selection.diagnosis || !selection.run) {
    return <EmptyState title="No investigation is published for this experiment" description="Its telemetry can still be explored." />;
  }
  return <>{children(selection.diagnosis)}</>;
}

export function FindingPanel({ selection, truth, compact = false }: {
  selection: Selection; truth: GroundTruth | null; /** Leaves out the chain and the missing evidence. */ compact?: boolean;
}) {
  return (
    <RunState selection={selection}>
      {(diagnosis) => {
        const finding = findingOf(selection.run!, diagnosis);
        const expected = truth?.expected_root_cause_component;
        return (
          <div className="flex flex-col gap-3">
            <div className={cn("border-l-2 pl-3", TONE_RULE[finding.tone])}>
              <p className="text-sm font-medium text-text-primary">
                <span aria-hidden="true">{finding.symbol} </span>
                {finding.label}
              </p>
              {finding.component ? <p className="mt-1 font-mono text-base break-words text-text-primary">{finding.component}</p> : null}
              {finding.mechanism ? <p className="mt-1 text-sm break-words text-text-secondary">{finding.mechanism}</p> : null}
              <p className="mt-1 text-xs text-text-muted">{finding.note}</p>
              {truth ? (
                <p className="mt-2 text-xs font-medium text-text-primary">
                  {expected === null
                    ? finding.component ? "Truth: no fault. Naming a cause is a false positive." : "Truth: no fault."
                    : finding.component?.includes(expected!) ? "Matches the injected cause." : `The injected cause was ${expected}.`}
                </p>
              ) : null}
            </div>
            {!compact && selection.run!.outcome?.links.length && selection.run!.outcome.status !== "no_fault_established" ? (
              <ChainList links={selection.run!.outcome.links} />
            ) : null}
            {!compact && selection.run!.outcome?.missing_evidence.length ? (
              <div>
                <Heading>Missing evidence</Heading>
                <ul className="mt-1 list-disc pl-4 text-xs text-text-secondary">
                  {selection.run!.outcome.missing_evidence.map((item) => <li key={item}>{item}</li>)}
                </ul>
              </div>
            ) : null}
          </div>
        );
      }}
    </RunState>
  );
}

export function ChainList({ links, onSelect }: { links: ChainLink[]; onSelect?: (evidenceId: string) => void }) {
  return (
    <ol aria-label="Causal chain" className="border-t border-rule-standard">
      {links.map((link) => (
        <li key={link.link} className="border-b border-rule-quiet py-1.5 text-xs">
          <span className="text-text-primary">
            <span aria-hidden="true">{link.established ? "✓ " : "✕ "}</span>
            {fieldLabel(link.link)}: {link.established ? "established" : "not established"}
          </span>
          <span className="block text-text-muted">{link.detail}</span>
          {onSelect && link.evidence_ids.length ? (
            <span className="mt-1 flex flex-wrap gap-1">
              {link.evidence_ids.map((id) => (
                <button key={id} type="button" onClick={() => onSelect(id)} className="rounded-sm border border-rule-standard px-1.5 font-mono text-text-secondary hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
                  {short(id)}
                </button>
              ))}
            </span>
          ) : null}
        </li>
      ))}
    </ol>
  );
}

export function ClaimList({
  claims,
  selected,
  onSelect,
}: {
  claims: Claim[];
  selected: string | null;
  onSelect: (claim: Claim) => void;
}) {
  if (!claims.length) return <p className="text-sm text-text-muted">The run produced no claims.</p>;
  return (
    <ul className="border-t border-rule-standard">
      {claims.map((claim) => (
        <li key={claim.field} className="border-b border-rule-standard">
          <button
            type="button"
            aria-pressed={selected === claim.field}
            onClick={() => onSelect(claim)}
            className="flex w-full flex-col gap-1 px-2 py-2.5 text-left hover:bg-surface-hover aria-pressed:bg-surface-selected focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring"
          >
            <span className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs text-text-muted">{fieldLabel(claim.field)}</span>
              <VerdictMark verdict={claim.verdict} />
            </span>
            <span className="text-sm break-words text-text-primary">{claim.value ?? "Not stated"}</span>
            {claim.evidence.length === 0 ? <span className="text-xs text-semantic-insufficient">No evidence cited</span> : null}
          </button>
        </li>
      ))}
    </ul>
  );
}

export function EvidenceInspector({ diagnosis, evidenceId }: { diagnosis: Diagnosis; evidenceId: string | null }) {
  const tool = diagnosis.toolEvidence.find((e) => e.evidence_id === evidenceId);
  const chunk = diagnosis.retrieved.find((e) => e.evidence_id === evidenceId);
  if (tool) {
    const flag = diagnosis.audit.failed_calls.includes(tool.evidence_id) ? "failed"
      : diagnosis.audit.rejected_calls.includes(tool.evidence_id) ? "rejected"
      : diagnosis.audit.empty_calls.includes(tool.evidence_id) ? "no data" : "observed";
    return (
      <div className="min-w-0">
        <p className="font-mono text-xs break-words text-text-muted">{tool.evidence_id}</p>
        <p className="mt-1 text-sm text-text-primary">{tool.tool}: {flag}</p>
        <p className="mt-3 text-xs text-text-muted">Request</p>
        <pre className="mt-1 overflow-x-auto font-mono text-xs text-text-secondary">{JSON.stringify(tool.args, null, 2)}</pre>
        <p className="mt-3 text-xs text-text-muted">Response</p>
        <pre className="mt-1 max-h-96 overflow-auto font-mono text-xs text-text-secondary">{JSON.stringify(tool.result, null, 2)}</pre>
      </div>
    );
  }
  if (chunk) {
    return (
      <div className="min-w-0">
        <p className="text-sm text-text-primary">Retrieved runbook text, not an observation of this incident</p>
        <p className="mt-2 text-xs whitespace-pre-wrap text-text-secondary">{chunk.text ?? chunk.summary}</p>
      </div>
    );
  }
  return (
    <p className="text-sm text-text-muted">
      {evidenceId ? `${evidenceId} is not among this run's recorded evidence.` : "Select a claim or a call to see exactly what it returned."}
    </p>
  );
}

export type Playback = ReturnType<typeof usePlayback>;

/** Playback for a recorded experiment, starting at the alert. */
export function useExperimentPlayback(experiment: Experiment): Playback {
  const count = experiment.metrics?.timestamps.length ?? 0;
  const alert = experiment.metrics ? indexAt(experiment.metrics.timestamps, experiment.alert.fired_at) : null;
  return usePlayback(count, alert ?? Math.max(0, count - 1));
}

export function markers(experiment: Experiment): { label: string; index: number }[] {
  const times = experiment.metrics?.timestamps;
  if (!times) return [];
  return [
    { label: "Fault starts", index: faultWindow(experiment.events, times)?.[0] },
    { label: "Alert", index: indexAt(times, experiment.alert.fired_at) },
    { label: "Fault removed", index: indexAt(times, experiment.events.find((e) => e.type === "fault_removed")?.at) },
  ].filter((mark): mark is { label: string; index: number } => mark.index != null);
}

export function Transport({ experiment, playback }: { experiment: Experiment; playback: Playback }) {
  const times = experiment.metrics?.timestamps;
  if (!times) return null;
  const time = times[playback.playhead];
  return (
    <div className="flex min-w-0 flex-wrap items-center gap-2">
      <Button variant="outline" size="sm" onClick={playback.toggle}>
        {playback.playing ? <Pause aria-hidden="true" /> : <Play aria-hidden="true" />}
        {playback.playing ? "Pause" : "Play"}
      </Button>
      <div role="group" aria-label="Playback speed" className="flex">
        {SPEEDS.map((speed) => (
          <button key={speed} type="button" aria-pressed={playback.speed === speed} onClick={() => playback.setSpeed(speed)} className="border border-rule-standard px-2 py-1 text-xs text-text-muted aria-pressed:bg-surface-selected aria-pressed:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
            {speed}x
          </button>
        ))}
      </div>
      <input
        type="range" min={0} max={times.length - 1} value={playback.playhead}
        onChange={(e) => playback.seek(Number(e.target.value))}
        aria-label="Playback position" aria-valuetext={clock(time)}
        className="min-w-32 flex-1 accent-text-primary"
      />
      <output className="font-mono text-sm text-text-primary">{clock(time)}</output>
      {markers(experiment).map((mark) => (
        <button key={mark.label} type="button" onClick={() => playback.seek(mark.index)} className="rounded-sm border border-rule-standard px-2 py-1 text-xs text-text-secondary hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
          {mark.label} {clock(times[mark.index])}
        </button>
      ))}
    </div>
  );
}

export function HealthStrip({ experiment, playhead, selected, onSelect }: { experiment: Experiment; playhead: number; selected: string; onSelect: (service: string) => void }) {
  if (!experiment.metrics) return null;
  return (
    <ul aria-label="Service health" className="grid gap-px border border-rule-standard bg-rule-standard sm:grid-cols-2 lg:grid-cols-4">
      {serviceHealth(experiment.metrics, playhead).map((health) => {
        const style = HEALTH_LABELS[health.state];
        return (
          <li key={health.service} className="min-w-0 bg-bg-base">
            <button
              type="button" aria-pressed={selected === health.service}
              onClick={() => onSelect(selected === health.service ? "" : health.service)}
              className={cn("w-full border-l-2 px-3 py-2 text-left hover:bg-surface-hover aria-pressed:bg-surface-selected focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring", TONE_RULE[HEALTH_TONE[health.state]])}
            >
              <span className="block truncate font-mono text-xs text-text-primary">{health.service}</span>
              <span className="block text-xs text-text-secondary">
                <span aria-hidden="true">{style.symbol} </span>{style.label}
              </span>
              <span className="block font-mono text-[11px] text-text-muted">
                {[
                  health.errorRate === null ? "no requests recorded" : `${health.errorRate.toFixed(0)}% err · ${health.latencyMs!.toFixed(0)} ms`,
                  health.cpu === null ? "CPU not recorded" : `CPU ${health.cpu.toFixed(0)}%`,
                ].join(" · ")}
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

/** One row per service on a shared time axis and a shared scale. */
export function MetricLanes({ experiment, measure, playhead, onSeek, window: range }: {
  experiment: Experiment; measure: Measure; playhead: number; onSeek: (index: number) => void; window?: [number, number] | null;
}) {
  const metrics = experiment.metrics;
  if (!metrics) return <EmptyState title="No time series was recorded" description={experiment.manifest.telemetry.metrics?.reason} />;
  const data = seriesFor(metrics, measure).map((s) => ({ service: s.service, values: measureSeries(s, measure) }));
  const max = Math.max(1e-9, ...data.flatMap((d) => d.values.map((v) => v ?? 0)));
  const count = metrics.timestamps.length;
  const shaded = range === undefined ? faultWindow(experiment.events, metrics.timestamps) : range;
  const x = (i: number) => (i / Math.max(1, count - 1)) * 600;
  const { title, unit } = MEASURE_LABELS[measure];
  return (
    <section aria-label={`${title} over time`} className="min-w-0">
      <p className="text-xs text-text-muted">
        {title} ({unit}), shared scale 0 to {max >= 10 ? max.toFixed(0) : max.toFixed(2)}{shaded ? ". Shaded: fault window." : "."}
      </p>
      <ul className="mt-1 border-t border-rule-standard">
        {data.map(({ service, values }) => {
          let open = false;
          const path = values.map((v, i) => {
            if (v === null) { open = false; return ""; }
            const step = `${open ? "L" : "M"}${x(i).toFixed(1)} ${(38 - (v / max) * 34).toFixed(1)}`;
            open = true;
            return step;
          }).join("");
          return (
            <li key={service} className="grid grid-cols-[minmax(0,9rem)_minmax(0,1fr)_4.5rem] items-center gap-2 border-b border-rule-quiet">
              <span className="truncate font-mono text-xs text-text-secondary">{service}</span>
              <svg
                viewBox="0 0 600 40" preserveAspectRatio="none" role="img" aria-label={`${title} for ${service}`}
                className="h-10 w-full cursor-crosshair touch-none"
                onPointerMove={(event) => {
                  const box = event.currentTarget.getBoundingClientRect();
                  onSeek(Math.min(count - 1, Math.max(0, Math.round(((event.clientX - box.left) / Math.max(1, box.width)) * (count - 1)))));
                }}
              >
                {shaded ? <rect x={x(shaded[0])} width={Math.max(1, x(shaded[1]) - x(shaded[0]))} y={0} height={40} className="fill-semantic-insufficient/15" /> : null}
                <path d={path} fill="none" className="stroke-semantic-observation" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
                <line x1={x(playhead)} x2={x(playhead)} y1={0} y2={40} className="stroke-text-muted" vectorEffect="non-scaling-stroke" />
              </svg>
              <span className="text-right font-mono text-xs text-text-primary">
                {values[playhead] == null ? "no data" : values[playhead]!.toFixed(values[playhead]! >= 10 ? 0 : 1)}
              </span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

export function MeasurePicker({ measure, onChange }: { measure: Measure; onChange: (measure: Measure) => void }) {
  return (
    <div role="group" aria-label="Measure" className="flex flex-wrap gap-1">
      {(Object.keys(MEASURE_LABELS) as Measure[]).map((key) => (
        <button key={key} type="button" aria-pressed={key === measure} onClick={() => onChange(key)} className="rounded-sm border border-rule-standard px-2.5 py-1 text-xs text-text-muted aria-pressed:bg-surface-selected aria-pressed:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
          {MEASURE_LABELS[key].title}
        </button>
      ))}
    </div>
  );
}
