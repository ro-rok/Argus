"use client";

import { useEffect, useMemo, useState } from "react";
import { Pause, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { clock, faultWindow, indexAt } from "@/lib/experiments/analysis";
import type { Experiment } from "@/lib/experiments/types";
import { LogExplorer } from "./log-explorer";
import { MetricPanels } from "./metric-panels";
import { ServiceMap } from "./service-map";

/** Map, charts and logs driven by one playhead. */
export function TelemetryView({ experiment }: { experiment: Experiment }) {
  const { metrics, logs, events, alert, manifest } = experiment;
  const count = metrics?.timestamps.length ?? 0;
  const alertIndex = useMemo(() => (metrics ? indexAt(metrics.timestamps, alert.fired_at) : null), [metrics, alert]);
  const [playhead, setPlayhead] = useState(alertIndex ?? Math.max(0, count - 1));
  const [playing, setPlaying] = useState(false);
  const [service, setService] = useState("");

  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => {
      setPlayhead((current) => {
        if (current >= count - 1) {
          setPlaying(false);
          return current;
        }
        return current + 1;
      });
    }, 250);
    return () => clearInterval(timer);
  }, [playing, count]);

  if (!metrics) return <RecordedSignals experiment={experiment} />;

  const window_ = faultWindow(events, metrics.timestamps);
  const time = metrics.timestamps[Math.min(playhead, count - 1)];
  const marks = [
    { label: "Fault starts", index: window_?.[0] },
    { label: "Alert", index: alertIndex },
    { label: "Fault removed", index: indexAt(metrics.timestamps, events.find((e) => e.type === "fault_removed")?.at) },
  ].filter((mark): mark is { label: string; index: number } => mark.index != null);

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-center gap-3 border-y border-rule-standard py-3">
        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            if (!playing && playhead >= count - 1) setPlayhead(0);
            setPlaying(!playing);
          }}
        >
          {playing ? <Pause aria-hidden="true" /> : <Play aria-hidden="true" />}
          {playing ? "Pause" : "Play"}
        </Button>
        <input
          type="range"
          min={0}
          max={count - 1}
          value={playhead}
          onChange={(e) => setPlayhead(Number(e.target.value))}
          aria-label="Playback position"
          aria-valuetext={clock(time)}
          className="min-w-40 flex-1 accent-text-primary"
        />
        <output className="font-mono text-sm text-text-primary">{clock(time)}</output>
        <div className="flex flex-wrap gap-2">
          {marks.map((mark) => (
            <button
              key={mark.label}
              type="button"
              onClick={() => setPlayhead(mark.index)}
              className="rounded-sm border border-rule-standard px-2 py-1 text-xs text-text-secondary hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
            >
              {mark.label} {clock(metrics.timestamps[mark.index])}
            </button>
          ))}
        </div>
      </div>

      <ServiceMap metrics={metrics} playhead={playhead} selected={service} onSelect={setService} />
      <MetricPanels metrics={metrics} playhead={playhead} onSeek={setPlayhead} faultWindow={window_} />
      <LogExplorer logs={logs} service={service} onService={setService} until={time} />

      {!manifest.telemetry.traces?.available ? (
        <p className="text-xs text-text-muted">Distributed traces: not available. {manifest.telemetry.traces?.reason}</p>
      ) : null}
    </div>
  );
}

/** Early recorded runs kept only the controller's readings and excerpts. */
function RecordedSignals({ experiment }: { experiment: Experiment }) {
  const { manifest, events } = experiment;
  const readings = events.filter((e) => e.type.endsWith("_observation"));
  const excerpts = events.filter((e) => e.type === "log_excerpt" && e.lines?.length);

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <p className="border-l-2 border-semantic-unavailable pl-3 text-sm text-text-secondary">
        No time series or timestamped logs for this run. {manifest.telemetry.metrics?.reason} {manifest.telemetry.logs?.reason}
      </p>
      <section aria-label="Recorded signal readings">
        <h3 className="text-sm font-medium text-text-primary">Signal readings</h3>
        <ul className="mt-2 flex flex-col gap-1 font-mono text-xs text-text-secondary">
          {readings.map((reading, i) => (
            <li key={i}>
              {reading.at ? `${clock(reading.at)} ` : ""}
              {reading.type.replace(/_/g, " ")}: {reading.service} {reading.metric}{" "}
              {typeof reading.value === "number" ? reading.value.toFixed(2) : "no value"} {reading.unit ?? ""}
            </li>
          ))}
        </ul>
      </section>
      {excerpts.map((excerpt, i) => (
        <details key={i} className="min-w-0">
          <summary className="cursor-pointer text-sm text-text-primary">
            Log excerpt, {excerpt.service} ({excerpt.lines!.length} lines, no timestamps)
          </summary>
          <pre className="mt-2 max-h-72 overflow-auto rounded-lg border border-rule-standard bg-surface-field p-3 font-mono text-xs text-text-secondary">
            {excerpt.lines!.join("\n")}
          </pre>
        </details>
      ))}
    </div>
  );
}
