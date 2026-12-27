import type { Experiment } from "@/lib/experiments/types";

const show = (value: unknown) => (typeof value === "object" ? JSON.stringify(value) : String(value));

function Facts({ title, entries }: { title: string; entries: [string, unknown][] }) {
  if (!entries.length) return null;
  return (
    <section aria-label={title} className="min-w-0">
      <h3 className="text-sm font-medium text-text-primary">{title}</h3>
      <dl className="mt-2 border-t border-rule-standard">
        {entries.map(([term, value]) => (
          <div key={term} className="grid grid-cols-[minmax(0,11rem)_minmax(0,1fr)] gap-3 border-b border-rule-quiet py-1 text-xs">
            <dt className="text-text-muted">{term.replace(/_/g, " ")}</dt>
            <dd className="font-mono break-words text-text-primary">{show(value)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

/** How this experiment was produced and what it contains. */
export function Overview({ experiment }: { experiment: Experiment }) {
  const { manifest, alert } = experiment;
  return (
    <div className="grid min-w-0 gap-8 lg:grid-cols-2">
      <Facts
        title="Alert the agent received"
        entries={Object.entries({ service: alert.service, text: alert.alert_text, symptoms: alert.symptoms.join("; "), fired_at: alert.fired_at })}
      />
      <Facts
        title="Production of this record"
        entries={Object.entries({
          captured_at: manifest.captured_at,
          ...(manifest.git_commit ? { git_commit: manifest.git_commit.slice(0, 12) } : {}),
          ...manifest.reproducibility,
          ...manifest.environment,
        })}
      />
      <Facts
        title="Telemetry"
        entries={Object.entries(manifest.telemetry).map(([name, t]) => [
          name,
          t.available ? `available${t.lines ? `, ${t.lines} lines` : ""}${t.series ? `, ${t.series} series` : ""}` : `not available. ${t.reason ?? ""}`,
        ])}
      />
      <Facts title="Capture outcome" entries={Object.entries(manifest.outcome ?? {})} />
      <Facts title="File hashes (SHA-256)" entries={Object.entries(manifest.files).map(([name, f]) => [name, f.sha256.slice(0, 24)])} />
    </div>
  );
}
