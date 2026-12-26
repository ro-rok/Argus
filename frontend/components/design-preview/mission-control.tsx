"use client";

/** A: everything about one incident on one screen, led by the dependency map. */
import { useState } from "react";
import Link from "next/link";
import { ServiceMap } from "@/components/experiments/service-map";
import { MEASURE_LABELS, dependencyEdges, windowStats, type Measure } from "@/lib/experiments/analysis";
import { PHASES, retrospective } from "@/lib/experiments/retrospective";
import type { Experiment } from "@/lib/experiments/types";
import { FindingPanel, Heading, HealthStrip, MeasurePicker, MetricLanes, Transport, mapMarks, useExperimentPlayback } from "./parts";
import { PreviewShell, type Selection } from "./shell";

function Calls({ experiment, playhead }: { experiment: Experiment; playhead: number }) {
  if (!experiment.metrics) return null;
  return (
    <ul aria-label="Calls between services" className="border-t border-rule-standard md:hidden">
      {dependencyEdges(experiment.metrics).map(({ from, to, series }) => {
        const stats = windowStats(series, playhead);
        return (
          <li key={`${from}>${to}`} className="flex flex-wrap justify-between gap-x-3 border-b border-rule-quiet py-1 font-mono text-xs">
            <span className="min-w-0 break-words text-text-secondary">{from} → {to}</span>
            <span className="text-text-primary">
              {!stats ? "∅ no calls" : stats.errorRate >= 5 ? `✕ ${stats.errorRate.toFixed(0)}% failing` : `✓ ${stats.latencyMs.toFixed(0)} ms`}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

function Availability({ experiment }: { experiment: Experiment }) {
  const { metrics, logs } = experiment;
  const services = [...new Set([...(metrics?.series.map((s) => s.service) ?? []), ...logs.map((l) => l.service)])].sort();
  const has = (service: string, kind: string) =>
    metrics?.series.some((s) => s.service === service && s.kind === kind) ?? false;
  const mark = (value: boolean) => (value ? <span className="text-text-primary">✓ recorded</span> : <span className="text-semantic-unavailable">∅ none</span>);
  return (
    <section aria-label="Evidence availability" className="min-w-0 overflow-x-auto">
      <Heading>What was recorded</Heading>
      <table className="mt-1 w-full border-collapse text-xs">
        <thead>
          <tr className="border-b border-rule-standard text-left text-text-muted">
            <th className="py-1 pr-3 font-medium">Service</th>
            <th className="py-1 pr-3 font-medium">Requests</th>
            <th className="py-1 pr-3 font-medium">CPU</th>
            <th className="py-1 font-medium">Logs</th>
          </tr>
        </thead>
        <tbody>
          {services.map((service) => (
            <tr key={service} className="border-b border-rule-quiet">
              <td className="py-1 pr-3 font-mono text-text-secondary">{service}</td>
              <td className="py-1 pr-3">{mark(has(service, "http"))}</td>
              <td className="py-1 pr-3">{mark(has(service, "utilization"))}</td>
              <td className="py-1">{mark(logs.some((l) => l.service === service))}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/** Hindsight view, offered only after the reveal: it uses the fault times. */
function BeforeAndAfter({ experiment }: { experiment: Experiment }) {
  const result = experiment.metrics ? retrospective(experiment.metrics, experiment.events) : null;
  if (!result) return <p className="text-xs text-text-muted">Fault times were not recorded, so there is no before and after.</p>;
  return (
    <section aria-label="Before, during and after" className="min-w-0 overflow-x-auto">
      <Heading>Before, during and after (hindsight)</Heading>
      <table className="mt-1 w-full border-collapse text-xs">
        <thead>
          <tr className="border-b border-rule-standard text-left text-text-muted">
            <th className="py-1 pr-3 font-medium">Service and measure</th>
            {PHASES.map((phase) => <th key={phase} className="py-1 pr-3 font-medium capitalize">{phase}</th>)}
          </tr>
        </thead>
        <tbody>
          {result.rows.map((row) => (
            <tr key={`${row.service}-${row.measure}`} className="border-b border-rule-quiet">
              <th scope="row" className="py-1 pr-3 text-left font-normal text-text-secondary">
                <span className="font-mono">{row.service}</span> · {MEASURE_LABELS[row.measure].title} ({MEASURE_LABELS[row.measure].unit})
              </th>
              {PHASES.map((phase) => (
                <td key={phase} className="py-1 pr-3 font-mono text-text-primary">
                  {row.values[phase] === null ? "unavailable" : row.values[phase]!.toFixed(1)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-1 text-xs text-text-muted">
        {result.recoverySeconds === null ? result.recoveryNote : `Back to baseline ${result.recoverySeconds} s after the fault was removed.`}
        {" "}The investigation never saw the fault times or anything after its observation point.
      </p>
    </section>
  );
}

function View({ selection }: { selection: Selection }) {
  const { experiment, truth, entry } = selection;
  const playback = useExperimentPlayback(experiment);
  const [measure, setMeasure] = useState<Measure>("error_rate");
  const [service, setService] = useState("");
  const runId = selection.summary?.id;

  return (
    <div className="flex min-w-0 flex-col gap-4">
      <header>
        <h1 className="text-xl font-semibold text-text-primary">{experiment.alert.service} alert</h1>
        <p className="max-w-[80ch] text-sm break-words text-text-secondary">{experiment.alert.alert_text}</p>
      </header>
      <HealthStrip experiment={experiment} playhead={playback.playhead} selected={service} onSelect={setService} />
      <div className="grid min-w-0 gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div className="flex min-w-0 flex-col gap-4">
          <section className="min-w-0 rounded-lg border border-rule-standard bg-surface-field p-3">
            <Heading>Dependency map</Heading>
            {experiment.metrics ? (
              <>
                <div className="mt-2 hidden md:block">
                  <ServiceMap metrics={experiment.metrics} playhead={playback.playhead} selected={service} onSelect={setService} marks={mapMarks(selection)} />
                </div>
                <Calls experiment={experiment} playhead={playback.playhead} />
              </>
            ) : (
              <p className="mt-2 text-sm text-text-muted">No time series was recorded for this run.</p>
            )}
          </section>
          <Transport experiment={experiment} playback={playback} />
          <div className="flex flex-col gap-2">
            <MeasurePicker measure={measure} onChange={setMeasure} />
            <MetricLanes experiment={experiment} measure={measure} playhead={playback.playhead} onSeek={playback.seek} />
          </div>
          {truth ? <BeforeAndAfter experiment={experiment} /> : null}
          <Availability experiment={experiment} />
        </div>
        <aside aria-label="Investigation findings" className="flex min-w-0 flex-col gap-3 self-start rounded-lg border border-rule-standard bg-surface-inspector p-3">
          <Heading>Investigation{runId ? ` · ${runId}` : ""}</Heading>
          <FindingPanel selection={selection} truth={truth} />
          <Link href={`/experiments/${entry.id}`} className="self-start border border-rule-emphasized px-3 py-1.5 text-sm text-text-primary hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
            Open the debugger
          </Link>
        </aside>
      </div>
    </div>
  );
}

export function MissionControl() {
  return <PreviewShell design="mission-control">{(selection) => <View selection={selection} />}</PreviewShell>;
}
