/**
 * Before, during and after the fault, computed with hindsight from the fault
 * times in events.json. For the reader only: an investigation never sees these
 * times, or anything after its own observation point.
 */
import { measureSeries, type Measure } from "./analysis";
import type { ExperimentEvent, Metrics } from "./types";

export type Phase = "baseline" | "fault" | "recovery";
export const PHASES: Phase[] = ["baseline", "fault", "recovery"];

export interface PhaseRow {
  service: string;
  measure: Measure;
  values: Record<Phase, number | null>;
}

export interface Retrospective {
  rows: PhaseRow[];
  /** Seconds from removing the fault until every service was back to normal. */
  recoverySeconds: number | null;
  recoveryNote: string;
}

const SETTLED_STEPS = 3;
const mean = (values: (number | null)[]) => {
  const present = values.filter((v): v is number => v !== null);
  return present.length ? present.reduce((a, b) => a + b, 0) / present.length : null;
};

function normal(measure: Measure, value: number, baseline: number): boolean {
  if (measure === "error_rate") return value < Math.max(5, 3 * baseline);
  if (measure === "latency_ms") return value < Math.max(2 * baseline, baseline + 50);
  return !(value >= 80 && value >= baseline + 30);
}

export function retrospective(metrics: Metrics, events: ExperimentEvent[]): Retrospective | null {
  const injected = events.find((e) => e.type === "fault_injected")?.at;
  const removed = events.find((e) => e.type === "fault_removed")?.at;
  if (!injected) return null;
  const at = (time: string) => {
    const index = metrics.timestamps.findIndex((t) => t >= time);
    return index === -1 ? metrics.timestamps.length : index;
  };
  const start = at(injected);
  const end = removed ? at(removed) : metrics.timestamps.length;

  const rows: (PhaseRow & { series: (number | null)[] })[] = [];
  for (const s of metrics.series) {
    const measures: Measure[] =
      s.kind === "http" ? ["error_rate", "latency_ms"] : s.kind === "utilization" ? ["utilization_percent"] : [];
    for (const measure of measures) {
      const series = measureSeries(s, measure);
      rows.push({
        service: s.service,
        measure,
        series,
        values: {
          baseline: mean(series.slice(0, start)),
          fault: mean(series.slice(start, end)),
          recovery: mean(series.slice(end)),
        },
      });
    }
  }

  let recoverySeconds: number | null = null;
  let recoveryNote = "The record ends before the fault was removed.";
  if (removed && end < metrics.timestamps.length) {
    const comparable = rows.filter((r) => r.values.baseline !== null);
    for (let i = end; i + SETTLED_STEPS <= metrics.timestamps.length; i += 1) {
      const settled = comparable.every((r) =>
        r.series.slice(i, i + SETTLED_STEPS).every((v) => v === null || normal(r.measure, v, r.values.baseline!)),
      );
      if (settled) {
        recoverySeconds = (i - end) * metrics.step_seconds;
        break;
      }
    }
    recoveryNote =
      recoverySeconds === null
        ? "Not back to baseline before the record ends."
        : "Time from removing the fault to three steps in a row within baseline.";
  }
  return { rows: rows.map(({ service, measure, values }) => ({ service, measure, values })), recoverySeconds, recoveryNote };
}
