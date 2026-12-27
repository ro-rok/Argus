"use client";

import { useState } from "react";
import { MEASURE_LABELS, clock, measureSeries, seriesFor, type Measure } from "@/lib/experiments/analysis";
import type { Metrics } from "@/lib/experiments/types";

const WIDTH = 520;
const HEIGHT = 120;
const PAD = { left: 4, right: 4, top: 8, bottom: 4 };

const format = (value: number | null) =>
  value === null ? "no data" : value >= 100 ? value.toFixed(0) : value.toFixed(value >= 10 ? 1 : 2);

/** Line segments that break where nothing was recorded. */
function path(values: (number | null)[], x: (i: number) => number, y: (v: number) => number): string {
  let d = "";
  let open = false;
  values.forEach((value, i) => {
    if (value === null) {
      open = false;
      return;
    }
    d += `${open ? "L" : "M"}${x(i).toFixed(1)} ${y(value).toFixed(1)}`;
    open = true;
  });
  return d;
}

/**
 * One panel per service on a shared scale, so services can be compared at a
 * glance. The fault window is shaded and the playhead is shared by all panels.
 */
export function MetricPanels({
  metrics,
  playhead,
  onSeek,
  faultWindow,
}: {
  metrics: Metrics;
  playhead: number;
  onSeek: (index: number) => void;
  faultWindow: [number, number] | null;
}) {
  const [measure, setMeasure] = useState<Measure>("error_rate");
  const series = seriesFor(metrics, measure);
  const data = series.map((s) => ({ service: s.service, values: measureSeries(s, measure) }));
  const max = Math.max(1e-9, ...data.flatMap((d) => d.values.map((v) => v ?? 0)));
  const count = metrics.timestamps.length;
  const x = (i: number) => PAD.left + (i / Math.max(1, count - 1)) * (WIDTH - PAD.left - PAD.right);
  const y = (v: number) => HEIGHT - PAD.bottom - (v / max) * (HEIGHT - PAD.top - PAD.bottom);
  const { unit } = MEASURE_LABELS[measure];

  return (
    <section aria-label="Metrics" className="flex min-w-0 flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="group" aria-label="Measure" className="flex flex-wrap gap-1">
          {(Object.keys(MEASURE_LABELS) as Measure[]).map((key) => (
            <button
              key={key}
              type="button"
              aria-pressed={key === measure}
              onClick={() => setMeasure(key)}
              className="rounded-sm border border-rule-standard px-2.5 py-1 text-xs text-text-muted aria-pressed:bg-surface-selected aria-pressed:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
            >
              {MEASURE_LABELS[key].title}
            </button>
          ))}
        </div>
        <p className="text-xs text-text-muted">
          Shared scale, 0 to {format(max)} {unit}
          {faultWindow ? ". Shaded: fault window." : ""}
        </p>
      </div>

      <div className="grid min-w-0 gap-3 md:grid-cols-2">
        {data.map(({ service, values }) => (
          <figure key={service} className="min-w-0 rounded-lg border border-rule-standard bg-surface-field p-3">
            <figcaption className="flex items-baseline justify-between gap-2 text-xs">
              <span className="truncate font-mono text-text-secondary">{service}</span>
              <span className="shrink-0 font-mono text-text-primary">
                {format(values[playhead] ?? null)}
                {values[playhead] != null ? ` ${unit}` : ""}
              </span>
            </figcaption>
            <svg
              viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
              preserveAspectRatio="none"
              className="mt-2 h-24 w-full cursor-crosshair touch-none"
              role="img"
              aria-label={`${MEASURE_LABELS[measure].title} for ${service}, peak ${format(Math.max(0, ...values.map((v) => v ?? 0)))} ${unit}`}
              onPointerMove={(event) => {
                const box = event.currentTarget.getBoundingClientRect();
                const ratio = (event.clientX - box.left) / Math.max(1, box.width);
                onSeek(Math.min(count - 1, Math.max(0, Math.round(ratio * (count - 1)))));
              }}
            >
              {faultWindow ? (
                <rect
                  x={x(faultWindow[0])}
                  width={Math.max(1, x(faultWindow[1]) - x(faultWindow[0]))}
                  y={0}
                  height={HEIGHT}
                  className="fill-semantic-insufficient/15"
                />
              ) : null}
              <line x1={0} x2={WIDTH} y1={HEIGHT - PAD.bottom} y2={HEIGHT - PAD.bottom} className="stroke-rule-standard" vectorEffect="non-scaling-stroke" />
              <path d={path(values, x, y)} fill="none" className="stroke-semantic-observation" strokeWidth={2} vectorEffect="non-scaling-stroke" />
              <line x1={x(playhead)} x2={x(playhead)} y1={0} y2={HEIGHT} className="stroke-text-muted" vectorEffect="non-scaling-stroke" />
            </svg>
          </figure>
        ))}
      </div>

      <details className="text-xs text-text-muted">
        <summary className="cursor-pointer">Show values as a table</summary>
        <div className="mt-2 max-h-64 overflow-auto">
          <table className="w-full border-collapse font-mono">
            <thead>
              <tr className="border-b border-rule-standard text-left">
                <th className="py-1 pr-3 font-medium">Time</th>
                {data.map((d) => (
                  <th key={d.service} className="py-1 pr-3 font-medium">
                    {d.service}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {metrics.timestamps.map((time, i) => (
                <tr key={time}>
                  <td className="pr-3">{clock(time)}</td>
                  {data.map((d) => (
                    <td key={d.service} className="pr-3">
                      {format(d.values[i] ?? null)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
