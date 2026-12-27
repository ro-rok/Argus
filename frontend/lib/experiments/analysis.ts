import type { ExperimentEvent, LogRecord, Metrics, Series } from "./types";

export type Measure = "error_rate" | "latency_ms" | "utilization_percent";

export const MEASURE_LABELS: Record<Measure, { title: string; unit: string }> = {
  error_rate: { title: "Error rate", unit: "%" },
  latency_ms: { title: "Average latency", unit: "ms" },
  utilization_percent: { title: "CPU utilisation", unit: "% of limit" },
};

/** One value per time step; `null` where nothing was recorded. */
export function measureSeries(series: Series, measure: Measure): (number | null)[] {
  if (measure === "utilization_percent") return series.value ?? [];
  const requests = series.requests ?? [];
  return requests.map((count, i) => {
    if (!count) return null;
    const total = measure === "error_rate" ? series.errors?.[i] : series.duration_ms?.[i];
    if (total == null) return null;
    return measure === "error_rate" ? (100 * total) / count : total / count;
  });
}

export function seriesFor(metrics: Metrics, measure: Measure): Series[] {
  const kind = measure === "utilization_percent" ? "utilization" : "http";
  return metrics.series.filter((s) => s.kind === kind);
}

/** Aggregate over the steps up to and including `index`, `window` steps long. */
export function windowStats(series: Series | undefined, index: number, window = 3) {
  if (!series?.requests) return null;
  let requests = 0;
  let errors = 0;
  let duration = 0;
  for (let i = Math.max(0, index - window + 1); i <= index; i += 1) {
    requests += series.requests[i] ?? 0;
    errors += series.errors?.[i] ?? 0;
    duration += series.duration_ms?.[i] ?? 0;
  }
  if (!requests) return null;
  return { requests, errorRate: (100 * errors) / requests, latencyMs: duration / requests };
}

export interface Edge {
  from: string;
  to: string;
  series: Series;
}

export function dependencyEdges(metrics: Metrics): Edge[] {
  return metrics.series
    .filter((s) => s.kind === "dependency" && s.dependency)
    .map((s) => ({ from: s.service, to: s.dependency as string, series: s }));
}

/** Index of the first time step at or after `time` (timestamps sort as text). */
export function indexAt(timestamps: string[], time: string | undefined): number | null {
  if (!time) return null;
  const index = timestamps.findIndex((t) => t >= time);
  return index === -1 ? null : index;
}

export function faultWindow(events: ExperimentEvent[], timestamps: string[]): [number, number] | null {
  const start = indexAt(timestamps, events.find((e) => e.type === "fault_injected")?.at);
  if (start === null) return null;
  const end = indexAt(timestamps, events.find((e) => e.type === "fault_removed")?.at);
  return [start, end ?? timestamps.length - 1];
}

export interface LogFilter {
  service: string;
  text: string;
  failuresOnly: boolean;
  until: string | null;
}

export function isFailureLine(record: LogRecord): boolean {
  const status = record.status_code;
  if (typeof status === "number") return status >= 400;
  if (typeof status === "string") return !/^[23]\d\d$/.test(status);
  return record.level === "ERROR";
}

export function filterLogs(logs: LogRecord[], filter: LogFilter): LogRecord[] {
  const needle = filter.text.trim().toLowerCase();
  return logs.filter(
    (record) =>
      (!filter.service || record.service === filter.service) &&
      (!filter.until || record.timestamp <= filter.until) &&
      (!filter.failuresOnly || isFailureLine(record)) &&
      (!needle || JSON.stringify(record).toLowerCase().includes(needle)),
  );
}

export const clock = (timestamp: string) => timestamp.slice(11, 19);
