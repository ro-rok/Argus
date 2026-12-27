"use client";

import { useMemo, useState } from "react";
import { clock, filterLogs, isFailureLine } from "@/lib/experiments/analysis";
import type { LogRecord } from "@/lib/experiments/types";
import { cn } from "@/lib/utils";

const SHOWN = 150;
const FIELD = "rounded-sm border border-rule-standard bg-surface-field px-2 py-1 text-xs text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring";

function describe(record: LogRecord): string {
  return [
    record.message,
    record.method,
    record.path ?? (record.dependency ? `to ${record.dependency}` : ""),
    record.status_code,
    record.duration_ms != null ? `${record.duration_ms} ms` : "",
  ]
    .filter((part) => part !== undefined && part !== "")
    .join(" ");
}

/** The recorded log lines, newest first, filtered without altering them. */
export function LogExplorer({
  logs,
  service,
  onService,
  until,
}: {
  logs: LogRecord[];
  service: string;
  onService: (service: string) => void;
  until: string | null;
}) {
  const [text, setText] = useState("");
  const [failuresOnly, setFailuresOnly] = useState(false);
  const [followPlayhead, setFollowPlayhead] = useState(true);
  const [open, setOpen] = useState<number | null>(null);
  const services = useMemo(() => [...new Set(logs.map((l) => l.service))].sort(), [logs]);
  const matches = useMemo(
    () => filterLogs(logs, { service, text, failuresOnly, until: followPlayhead ? until : null }),
    [logs, service, text, failuresOnly, followPlayhead, until],
  );
  const shown = matches.slice(-SHOWN).reverse();

  return (
    <section aria-label="Logs" className="flex min-w-0 flex-col gap-2">
      <div className="flex flex-wrap items-center gap-3">
        <select aria-label="Service" value={service} onChange={(e) => onService(e.target.value)} className={FIELD}>
          <option value="">All services</option>
          {services.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
        <input
          type="search"
          aria-label="Search log text"
          placeholder="Search text, for example 502"
          value={text}
          onChange={(e) => setText(e.target.value)}
          className={cn(FIELD, "w-56")}
        />
        <label className="flex items-center gap-1.5 text-xs text-text-secondary">
          <input type="checkbox" checked={failuresOnly} onChange={(e) => setFailuresOnly(e.target.checked)} />
          Failures only
        </label>
        <label className="flex items-center gap-1.5 text-xs text-text-secondary">
          <input type="checkbox" checked={followPlayhead} onChange={(e) => setFollowPlayhead(e.target.checked)} />
          Up to the playhead
        </label>
        <p className="text-xs text-text-muted" role="status">
          {matches.length} matching lines{matches.length > SHOWN ? `, newest ${SHOWN} shown` : ""}
        </p>
      </div>

      {shown.length === 0 ? (
        <p className="border-y border-dashed border-rule-standard py-6 text-center text-sm text-text-muted">
          No recorded line matches. An empty search says nothing about whether something failed.
        </p>
      ) : (
        <ul className="max-h-96 overflow-auto rounded-lg border border-rule-standard bg-surface-field font-mono text-xs">
          {shown.map((record, i) => (
            <li key={`${record.timestamp}-${i}`} className="border-b border-rule-quiet last:border-0">
              <button
                type="button"
                aria-expanded={open === i}
                onClick={() => setOpen(open === i ? null : i)}
                className="grid w-full grid-cols-[4.5rem_minmax(0,11rem)_minmax(0,1fr)] gap-2 px-3 py-1 text-left hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring"
              >
                <span className="text-text-muted">{clock(record.timestamp)}</span>
                <span className="truncate text-text-secondary">{record.service}</span>
                <span className={cn("truncate", isFailureLine(record) ? "text-semantic-failed" : "text-text-primary")}>
                  {describe(record)}
                </span>
              </button>
              {open === i ? (
                <pre className="overflow-x-auto bg-surface-inspector px-3 py-2 text-text-secondary">{JSON.stringify(record, null, 2)}</pre>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
