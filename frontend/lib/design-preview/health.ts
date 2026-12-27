/**
 * What each service looks like at one moment, for display. The thresholds are
 * those of the backend's ARGUS_BASELINE_V1, applied to the last three steps.
 */
import { windowStats } from "@/lib/experiments/analysis";
import type { Metrics } from "@/lib/experiments/types";

export type HealthState = "failing" | "slow" | "saturated" | "ok" | "no_data";

export const HEALTH_LABELS: Record<HealthState, { symbol: string; label: string }> = {
  failing: { symbol: "✕", label: "failing" },
  slow: { symbol: "◷", label: "slow" },
  saturated: { symbol: "▲", label: "CPU saturated" },
  ok: { symbol: "✓", label: "normal" },
  no_data: { symbol: "∅", label: "no data" },
};

export interface ServiceHealth {
  service: string;
  state: HealthState;
  errorRate: number | null;
  latencyMs: number | null;
  cpu: number | null;
}

const BASELINE_STEPS = 12;

export function serviceHealth(metrics: Metrics, playhead: number): ServiceHealth[] {
  const services = [...new Set(metrics.series.filter((s) => s.kind !== "dependency").map((s) => s.service))];
  return services.map((service) => {
    const http = metrics.series.find((s) => s.kind === "http" && s.service === service);
    const cpu = metrics.series.find((s) => s.kind === "utilization" && s.service === service)?.value?.[playhead] ?? null;
    const now = windowStats(http, playhead);
    const before = windowStats(http, BASELINE_STEPS - 1, BASELINE_STEPS);
    const slow = now && before ? now.latencyMs >= Math.max(2 * before.latencyMs, before.latencyMs + 50) : false;
    const state: HealthState =
      now && now.errorRate >= 5 ? "failing"
      : cpu !== null && cpu >= 80 ? "saturated"
      : slow ? "slow"
      : now || cpu !== null ? "ok"
      : "no_data";
    return { service, state, errorRate: now?.errorRate ?? null, latencyMs: now?.latencyMs ?? null, cpu };
  });
}
