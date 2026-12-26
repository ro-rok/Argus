"use client";

/**
 * C: break a service in the in-browser simulator, or replay a recorded
 * experiment. Generated telemetry and recorded captures are never mixed, and a
 * generated run has no AI diagnosis.
 */
import { useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { toExperiment } from "@/components/experiments/chaos-lab";
import { LogExplorer } from "@/components/experiments/log-explorer";
import { ServiceMap } from "@/components/experiments/service-map";
import { Button } from "@/components/ui/button";
import type { Measure } from "@/lib/experiments/analysis";
import {
  SCENARIOS, SEVERITIES, exportBundle, normalizeConfig, simulate,
  type ScenarioId, type Simulation, type SimulationConfig,
} from "@/lib/experiments/simulate";
import type { Experiment, GroundTruth } from "@/lib/experiments/types";
import { FindingPanel, Heading, MeasurePicker, MetricLanes, Transport, mapMarks, useExperimentPlayback } from "./parts";
import { PreviewShell, type Selection } from "./shell";

const DEFAULT: SimulationConfig = { scenario: "dependency_failure", service: "payment-service", severity: "high", durationSeconds: 120, seed: 11 };
const DURATIONS = [60, 120, 180, 300];
const FIELD = "w-full rounded-sm border border-rule-standard bg-surface-field px-2 py-1.5 text-sm text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring";
const CHOICE = "flex-1 rounded-sm border border-rule-standard py-1 text-xs text-text-muted aria-pressed:bg-surface-selected aria-pressed:text-text-primary disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring";

/** Only values the simulator honours are read back from the URL. */
export function configFromParams(params: URLSearchParams): SimulationConfig {
  const scenario = (Object.keys(SCENARIOS) as ScenarioId[]).find((id) => id === params.get("scenario")) ?? DEFAULT.scenario;
  const allowed: readonly string[] = SCENARIOS[scenario].services;
  const service = params.get("service") ?? "";
  const seed = Number(params.get("seed") ?? DEFAULT.seed);
  const duration = Number(params.get("duration") ?? DEFAULT.durationSeconds);
  return {
    scenario,
    service: (allowed.includes(service) ? service : allowed[0]) as SimulationConfig["service"],
    severity: SEVERITIES.find((s) => s === params.get("severity")) ?? DEFAULT.severity,
    durationSeconds: DURATIONS.includes(duration) ? duration : DEFAULT.durationSeconds,
    seed: Number.isInteger(seed) && seed >= 0 && seed <= 4294967295 ? seed : DEFAULT.seed,
  };
}

async function save(name: string, files: Record<string, string>) {
  const url = URL.createObjectURL(new Blob([JSON.stringify({ files })], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `${name}.json`;
  link.click();
  URL.revokeObjectURL(url);
}

async function exportRecorded(id: string, experiment: Experiment) {
  const names = Object.keys(experiment.manifest.files).filter((name) => name !== "ground_truth.json");
  const files: Record<string, string> = {};
  for (const name of ["manifest.json", ...names]) {
    files[name] = await (await fetch(`/experiments/${id}/${name}`)).text();
  }
  await save(id, files);
}

function Stage({ experiment, marks, footer }: { experiment: Experiment; marks: Record<string, string>; footer: React.ReactNode }) {
  const playback = useExperimentPlayback(experiment);
  const [measure, setMeasure] = useState<Measure>("error_rate");
  const [service, setService] = useState("");
  const time = experiment.metrics?.timestamps[playback.playhead] ?? null;
  return (
    <div className="flex min-w-0 flex-col gap-4">
      {experiment.metrics ? (
        <div className="min-w-0 rounded-lg border border-rule-standard bg-surface-field p-3">
          <Heading>Where the failure spreads</Heading>
          <div className="mt-2">
            <ServiceMap metrics={experiment.metrics} playhead={playback.playhead} selected={service} onSelect={setService} marks={marks} />
          </div>
        </div>
      ) : (
        <p className="text-sm text-text-muted">No time series was recorded for this run.</p>
      )}
      <div className="sticky bottom-0 z-10 border-y border-rule-standard bg-bg-base py-2">
        <Transport experiment={experiment} playback={playback} />
      </div>
      <MeasurePicker measure={measure} onChange={setMeasure} />
      <MetricLanes experiment={experiment} measure={measure} playhead={playback.playhead} onSeek={playback.seek} />
      <LogExplorer logs={experiment.logs} service={service} onService={setService} until={time} />
      {footer}
    </div>
  );
}

function Controls({ config, generated, onGenerate, onReset }: {
  config: SimulationConfig; generated: boolean; onGenerate: (config: SimulationConfig) => void; onReset: () => void;
}) {
  const [draft, setDraft] = useState(config);
  const update = (patch: Partial<SimulationConfig>) =>
    setDraft((current) => {
      const next = { ...current, ...patch };
      const allowed: readonly string[] = SCENARIOS[next.scenario].services;
      return { ...next, service: allowed.includes(next.service) ? next.service : SCENARIOS[next.scenario].services[0] };
    });
  const stale = generated && JSON.stringify(normalizeConfig(draft)) !== JSON.stringify(normalizeConfig(config));
  return (
    <form aria-label="Simulation configuration" className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); onGenerate(draft); }}>
      <details open className="group">
        <summary className="cursor-pointer text-sm text-text-primary lg:hidden">
          {SCENARIOS[draft.scenario].label} · {draft.service} · {draft.severity} · seed {draft.seed}
        </summary>
        <div className="mt-2 flex flex-col gap-3 lg:mt-0">
          <label className="flex flex-col gap-1 text-xs text-text-muted">
            Fault
            <select value={draft.scenario} onChange={(e) => update({ scenario: e.target.value as ScenarioId })} className={FIELD}>
              {Object.entries(SCENARIOS).map(([id, s]) => <option key={id} value={id}>{s.label}</option>)}
            </select>
            <span>{SCENARIOS[draft.scenario].description}</span>
          </label>
          <label className="flex flex-col gap-1 text-xs text-text-muted">
            Target service
            <select value={draft.service} onChange={(e) => update({ service: e.target.value as SimulationConfig["service"] })} className={FIELD}>
              {SCENARIOS[draft.scenario].services.map((name) => <option key={name}>{name}</option>)}
            </select>
          </label>
          <div role="group" aria-label="Severity" className="flex gap-1">
            {SEVERITIES.map((severity) => (
              <button key={severity} type="button" aria-pressed={draft.severity === severity} disabled={draft.scenario === "healthy"} onClick={() => update({ severity })} className={`${CHOICE} capitalize`}>
                {severity}
              </button>
            ))}
          </div>
          <label className="flex flex-col gap-1 text-xs text-text-muted">
            Fault duration
            <select value={draft.durationSeconds} onChange={(e) => update({ durationSeconds: Number(e.target.value) })} className={FIELD}>
              {DURATIONS.map((s) => <option key={s} value={s}>{s} seconds</option>)}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs text-text-muted">
            Seed
            <input type="number" min={0} max={4294967295} value={draft.seed} onChange={(e) => update({ seed: Number(e.target.value) })} className={`${FIELD} font-mono`} />
          </label>
        </div>
      </details>
      <Button type="submit">Generate telemetry</Button>
      <Button type="button" variant="outline" disabled={!generated} onClick={() => { setDraft(DEFAULT); onReset(); }}>Reset</Button>
      {stale ? <p role="status" className="text-xs text-text-secondary">Settings changed. The run shown is still the previous one.</p> : null}
    </form>
  );
}

function Generated({ simulation }: { simulation: Simulation }) {
  const [truth, setTruth] = useState<GroundTruth | null>(null);
  const experiment = useMemo(() => toExperiment(simulation), [simulation]);
  const actual = truth?.expected_root_cause_component;
  return (
    <div className="flex min-w-0 flex-col gap-3">
      <p className="self-start border border-semantic-insufficient px-2 py-0.5 text-xs font-medium text-text-primary">
        SIMULATED: generated in your browser, not from a running system
      </p>
      <p className="text-sm break-words text-text-secondary">{simulation.alert.alert_text}</p>
      {truth ? (
        <p className="border-l-2 border-semantic-human pl-3 text-sm text-text-primary">{truth.mechanism_summary}</p>
      ) : (
        <Button variant="outline" size="sm" className="self-start" onClick={() => setTruth(simulation.groundTruth)}>Reveal ground truth</Button>
      )}
      <Stage
        experiment={experiment}
        marks={actual ? { [actual]: "true cause" } : {}}
        footer={
          <section aria-label="Investigation of this run" className="flex flex-col gap-2 border-t border-rule-standard pt-3">
            <Heading>Investigation</Heading>
            <p className="text-sm text-text-secondary">
              No model has looked at this run, so there is no diagnosis to show. To investigate it, export the bundle and run
              these in the repository with your own model key:
            </p>
            <pre className="overflow-x-auto rounded-lg border border-rule-standard bg-surface-field p-3 font-mono text-xs text-text-secondary">
              {`python -m argus_lab unpack ~/Downloads/${simulation.experimentId}.json ../experiments\npython -m argus_lab diagnose ../experiments/${simulation.experimentId} my-run`}
            </pre>
            <Button variant="outline" size="sm" className="self-start" onClick={() => exportBundle(simulation).then((files) => save(simulation.experimentId, files))}>
              Export experiment
            </Button>
          </section>
        }
      />
    </div>
  );
}

function View({ selection }: { selection: Selection }) {
  const router = useRouter();
  const params = useSearchParams();
  const source = params.get("source") === "recorded" ? "recorded" : "generate";
  const config = configFromParams(new URLSearchParams(params.toString()));
  const generated = params.get("go") === "1";
  const key = JSON.stringify(normalizeConfig(config));
  // Deterministic: the same settings and seed always give the same bytes.
  const simulation = useMemo(() => (generated ? simulate(JSON.parse(key) as SimulationConfig) : null), [generated, key]);

  const go = (entries: Record<string, string>) => router.replace(`/design-preview/sandbox?${new URLSearchParams(entries)}`, { scroll: false });
  const toSource = (next: "generate" | "recorded") =>
    go(next === "recorded" ? { source: "recorded", experiment: selection.entry.id } : {});

  return (
    <div className="flex min-w-0 flex-col gap-4">
      <h1 className="text-xl font-semibold text-text-primary">Chaos sandbox</h1>
      <div className="grid min-w-0 gap-6 lg:grid-cols-[16rem_minmax(0,1fr)]">
        <div className="flex flex-col gap-4 self-start lg:sticky lg:top-20">
          <div role="group" aria-label="Data source" className="flex gap-1">
            <button type="button" aria-pressed={source === "generate"} onClick={() => toSource("generate")} className={CHOICE}>Generate</button>
            <button type="button" aria-pressed={source === "recorded"} onClick={() => toSource("recorded")} className={CHOICE}>Recorded</button>
          </div>
          {source === "generate" ? (
            <Controls
              key={key}
              config={config}
              generated={generated}
              onGenerate={(next) => go({
                scenario: next.scenario, service: next.service, severity: next.severity,
                duration: String(next.durationSeconds), seed: String(next.seed), go: "1",
              })}
              onReset={() => go({})}
            />
          ) : (
            <div className="flex flex-col gap-3">
              <p className="text-xs text-text-muted">A stored experiment and a stored investigation. Nothing is run again.</p>
              <Button variant="outline" size="sm" onClick={() => exportRecorded(selection.entry.id, selection.experiment)}>Export experiment</Button>
              <Heading>Recorded investigation</Heading>
              <FindingPanel selection={selection} truth={selection.truth} />
            </div>
          )}
        </div>
        <div className="min-w-0">
          {source === "recorded" ? (
            <Stage experiment={selection.experiment} marks={mapMarks(selection)} footer={null} />
          ) : simulation ? (
            <Generated key={simulation.experimentId} simulation={simulation} />
          ) : (
            <p className="border-y border-dashed border-rule-standard px-4 py-16 text-center text-sm text-text-muted">
              Choose a fault and generate it. The same settings and seed always produce identical telemetry, with no backend or
              model call.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

export function Sandbox() {
  return <PreviewShell design="sandbox">{(selection) => <View selection={selection} />}</PreviewShell>;
}
