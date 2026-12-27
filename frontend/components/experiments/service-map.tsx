import { dependencyEdges, windowStats } from "@/lib/experiments/analysis";
import type { Metrics } from "@/lib/experiments/types";
import { cn } from "@/lib/utils";

/** Fixed left-to-right layout of the testbed, so it never moves between runs. */
const LAYOUT: Record<string, [number, number]> = {
  gateway: [0, 1],
  "product-catalog-service": [1, 0],
  "checkout-service": [1, 2],
  "payment-service": [2, 2],
};
const BOX = { width: 196, height: 64 };
const position = ([column, row]: [number, number]) => ({ x: 8 + column * 272, y: 8 + row * 62 });
const FAILING = 5;

const summary = (stats: ReturnType<typeof windowStats>) =>
  stats ? `${stats.errorRate.toFixed(0)}% errors · ${stats.latencyMs.toFixed(0)} ms` : "no data";

/**
 * Services and the calls between them over the three steps ending at the
 * playhead. State is written in words as well as drawn, so it does not depend
 * on colour.
 */
export function ServiceMap({
  metrics,
  playhead,
  selected,
  onSelect,
  marks = {},
}: {
  metrics: Metrics;
  playhead: number;
  selected: string;
  onSelect: (service: string) => void;
  /** A written label on a service, such as the named cause or the true one. */
  marks?: Record<string, string>;
}) {
  const http = new Map(metrics.series.filter((s) => s.kind === "http").map((s) => [s.service, s]));
  const edges = dependencyEdges(metrics);

  return (
    <section aria-label="Service dependency map" className="min-w-0 overflow-x-auto">
      <svg viewBox="0 0 756 204" className="h-auto w-full min-w-[600px]">
        {edges.map(({ from, to, series }) => {
          if (!LAYOUT[from] || !LAYOUT[to]) return null;
          const a = position(LAYOUT[from]);
          const b = position(LAYOUT[to]);
          const stats = windowStats(series, playhead);
          const failing = (stats?.errorRate ?? 0) >= FAILING;
          const start = { x: a.x + BOX.width, y: a.y + BOX.height / 2 };
          const end = { x: b.x, y: b.y + BOX.height / 2 };
          return (
            <g key={`${from}>${to}`}>
              <line
                x1={start.x} y1={start.y} x2={end.x} y2={end.y}
                className={failing ? "stroke-semantic-failed" : "stroke-rule-emphasized"}
                strokeWidth={failing ? 2.5 : 1.5}
                strokeDasharray={stats ? undefined : "4 4"}
              />
              <text
                x={(start.x + end.x) / 2} y={(start.y + end.y) / 2 - 5}
                textAnchor="middle"
                className={cn("text-[11px]", failing ? "fill-text-primary" : "fill-text-muted")}
              >
                {stats ? `${stats.errorRate.toFixed(0)}%` : "no calls"}
              </text>
              <title>{`${from} calls ${to}: ${summary(stats)}`}</title>
            </g>
          );
        })}
        {Object.entries(LAYOUT).map(([service, cell]) => {
          const { x, y } = position(cell);
          const stats = windowStats(http.get(service), playhead);
          const failing = (stats?.errorRate ?? 0) >= FAILING;
          const active = selected === service;
          return (
            <g
              key={service}
              role="button"
              tabIndex={0}
              aria-pressed={active}
              aria-label={`${service}: ${summary(stats)}${failing ? ", failing" : ""}${marks[service] ? `, ${marks[service]}` : ""}. Filter logs to this service.`}
              onClick={() => onSelect(active ? "" : service)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  onSelect(active ? "" : service);
                }
              }}
              className="cursor-pointer focus-visible:[&>rect]:stroke-focus-ring"
            >
              <rect
                x={x} y={y} width={BOX.width} height={BOX.height} rx={6}
                className={cn(
                  active ? "fill-surface-selected" : "fill-surface-field",
                  failing ? "stroke-semantic-failed" : "stroke-rule-standard",
                )}
                strokeWidth={failing || active ? 2 : 1}
              />
              <text x={x + 12} y={y + 24} className="fill-text-primary font-mono text-[12px]">{service}</text>
              <text x={x + 12} y={y + 46} className="fill-text-muted text-[11px]">
                {failing ? "✕ " : ""}
                {summary(stats)}
              </text>
              {marks[service] ? (
                <text x={x + BOX.width - 8} y={y - 1} textAnchor="end" className="fill-text-primary text-[11px] font-medium">
                  {marks[service]}
                </text>
              ) : null}
            </g>
          );
        })}
      </svg>
    </section>
  );
}
