"use client";

import { useState } from "react";
import Link from "next/link";
import featured from "@/featured-runs.json";
import { Button } from "@/components/ui/button";
import {
  SCENARIOS, SEVERITIES, SIMULATOR_VERSION, STEP_SECONDS, exportBundle, normalizeConfig, simulate,
  type ScenarioId, type Simulation, type SimulationConfig,
} from "@/lib/experiments/simulate";
import type { Experiment, GroundTruth, Metrics } from "@/lib/experiments/types";
import { cn } from "@/lib/utils";
import { GroundTruthReveal } from "./ground-truth";
import { TelemetryView } from "./telemetry-view";

const DEFAULT: SimulationConfig = {
  scenario: "dependency_failure", service: "payment-service", severity: "high", durationSeconds: 120, seed: 11,
};
const DURATIONS = [60, 120, 180, 300];
const FIELD = "w-full rounded-sm border border-rule-standard bg-surface-field px-2 py-1.5 text-sm text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring";

export function toExperiment(simulation: Simulation): Experiment {
  return {
    manifest: {
      experiment_id: simulation.experimentId,
      origin: "simulated",
      captured_at: simulation.timestamps[0],
      reproducibility: { generator: SIMULATOR_VERSION, config: simulation.config },
      telemetry: {
        logs: { available: true, lines: simulation.logs.length },
        metrics: { available: true, series: simulation.series.length },
        traces: { available: false, reason: "The simulator generates no distributed traces." },
      },
      files: {},
    },
    alert: simulation.alert,
    metrics: { step_seconds: STEP_SECONDS, timestamps: simulation.timestamps, series: simulation.series } as Metrics,
    logs: simulation.logs as unknown as Experiment["logs"],
    events: simulation.events,
  };
}

async function download(simulation: Simulation) {
  const files = await exportBundle(simulation);
  const url = URL.createObjectURL(new Blob([JSON.stringify({ files })], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `${simulation.experimentId}.json`;
  link.click();
  URL.revokeObjectURL(url);
}

/** Configure a fault, generate its telemetry in the browser, then explore it. */
export function ChaosLab() {
  const [config, setConfig] = useState<SimulationConfig>(DEFAULT);
  const [simulation, setSimulation] = useState<Simulation | null>(null);
  const [truth, setTruth] = useState<GroundTruth | null>(null);
  const stale = simulation !== null && JSON.stringify(normalizeConfig(config)) !== JSON.stringify(simulation.config);
  const services = SCENARIOS[config.scenario].services;

  const update = (patch: Partial<SimulationConfig>) =>
    setConfig((current) => {
      const next = { ...current, ...patch };
      const allowed: readonly string[] = SCENARIOS[next.scenario].services;
      return { ...next, service: allowed.includes(next.service) ? next.service : SCENARIOS[next.scenario].services[0] };
    });

  return (
    <div className="grid min-w-0 gap-8 lg:grid-cols-[17rem_minmax(0,1fr)]">
      <form
        aria-label="Simulation configuration"
        className="flex flex-col gap-4 self-start lg:sticky lg:top-20"
        onSubmit={(event) => {
          event.preventDefault();
          setTruth(null);
          setSimulation(simulate(config));
        }}
      >
        <label className="flex flex-col gap-1 text-xs text-text-muted">
          Scenario
          <select value={config.scenario} onChange={(e) => update({ scenario: e.target.value as ScenarioId })} className={FIELD}>
            {Object.entries(SCENARIOS).map(([id, s]) => (
              <option key={id} value={id}>{s.label}</option>
            ))}
          </select>
          <span>{SCENARIOS[config.scenario].description}</span>
        </label>
        <label className="flex flex-col gap-1 text-xs text-text-muted">
          Service
          <select value={config.service} onChange={(e) => update({ service: e.target.value as SimulationConfig["service"] })} className={FIELD}>
            {services.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </label>
        <fieldset className="flex flex-col gap-1">
          <legend className="text-xs text-text-muted">Severity</legend>
          <div className="mt-1 flex gap-1">
            {SEVERITIES.map((severity) => (
              <button
                key={severity}
                type="button"
                aria-pressed={config.severity === severity}
                disabled={config.scenario === "healthy"}
                onClick={() => update({ severity })}
                className="flex-1 rounded-sm border border-rule-standard py-1 text-xs capitalize text-text-muted aria-pressed:bg-surface-selected aria-pressed:text-text-primary disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
              >
                {severity}
              </button>
            ))}
          </div>
        </fieldset>
        <label className="flex flex-col gap-1 text-xs text-text-muted">
          Fault duration
          <select value={config.durationSeconds} onChange={(e) => update({ durationSeconds: Number(e.target.value) })} className={FIELD}>
            {DURATIONS.map((seconds) => (
              <option key={seconds} value={seconds}>{seconds} seconds</option>
            ))}
          </select>
        </label>
        <div className="flex items-end gap-2">
          <label className="flex min-w-0 flex-1 flex-col gap-1 text-xs text-text-muted">
            Seed
            <input type="number" min={0} max={4294967295} value={config.seed} onChange={(e) => update({ seed: Number(e.target.value) })} className={cn(FIELD, "font-mono")} />
          </label>
          <Button type="button" variant="outline" size="sm" onClick={() => update({ seed: Math.floor(Math.random() * 100000) })}>
            Randomise
          </Button>
        </div>
        <Button type="submit">Generate telemetry</Button>
        <Button
          type="button"
          variant="outline"
          disabled={!simulation}
          onClick={() => {
            setSimulation(null);
            setTruth(null);
            setConfig(DEFAULT);
          }}
        >
          Reset
        </Button>
      </form>

      <div className="flex min-w-0 flex-col gap-6">
        {!simulation ? (
          <p className="border-y border-dashed border-rule-standard px-4 py-16 text-center text-sm text-text-muted">
            Choose a fault and generate it. The same settings and seed always produce identical telemetry, in your browser,
            with no backend or model call.
          </p>
        ) : (
          <>
            <p className="self-start border border-semantic-insufficient px-2 py-0.5 text-xs font-medium text-text-primary">
              SIMULATED: generated telemetry, not from a running system
            </p>
            {stale ? (
              <p role="status" className="text-sm text-text-secondary">
                The settings changed. What you see is still the previous run; generate again to update it.
              </p>
            ) : null}
            <p className="text-sm break-words text-text-secondary">{simulation.alert.alert_text}</p>
            <GroundTruthReveal
              truth={truth}
              load={() => Promise.resolve(simulation.groundTruth)}
              onReveal={setTruth}
            />
            <TelemetryView key={simulation.experimentId} experiment={toExperiment(simulation)} />
            <Investigate simulation={simulation} onExport={() => download(simulation)} />
          </>
        )}
      </div>
    </div>
  );
}

/** Configurations with a published investigation, so the link below never leads nowhere. */
export const PREPARED = Object.entries(featured.experiments)
  .filter(([, runs]) => runs.length > 0)
  .map(([id]) => id);

function Investigate({ simulation, onExport }: { simulation: Simulation; onExport: () => void }) {
  const id = simulation.experimentId;
  return (
    <section aria-label="Investigate this simulation" className="flex flex-col gap-3 border-t border-rule-standard pt-4">
      <h2 className="text-sm font-medium text-text-primary">Investigate this run</h2>
      {PREPARED.includes(id) ? (
        <p className="text-sm text-text-secondary">
          This exact configuration has recorded investigations.{" "}
          <Link href={`/experiments/${id}`} className="text-text-primary underline underline-offset-2">
            Open them in the debugger
          </Link>
          .
        </p>
      ) : (
        <p className="text-sm text-text-secondary">
          No investigation is published for this configuration. This site does not run models for visitors. To investigate
          it, export the bundle and run these two commands in the repository with your own Groq key:
        </p>
      )}
      {PREPARED.includes(id) ? null : (
        <pre className="overflow-x-auto rounded-lg border border-rule-standard bg-surface-field p-3 font-mono text-xs text-text-secondary">
          {`python -m argus_lab unpack ~/Downloads/${id}.json ../experiments\npython -m argus_lab diagnose ../experiments/${id} my-run`}
        </pre>
      )}
      <div>
        <Button variant="outline" size="sm" onClick={onExport}>
          Export experiment
        </Button>
      </div>
    </section>
  );
}
