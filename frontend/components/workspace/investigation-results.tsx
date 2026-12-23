"use client";

import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { StatusBadge } from "@/components/status/status-badge";
import { useNow } from "@/lib/hooks/use-now";
import { formatConfidence, formatRelativeTime, type InvestigationIndexEntry } from "@/lib/workspace/investigation-index";
import { cn } from "@/lib/utils";
import { SourceTag } from "./workspace-ui";

/** One row per investigation. Rendered as a list of links rather than a
 * <table> so every row is a single, keyboard-reachable target and the layout
 * can reflow to a stacked card below `md` without duplicating markup. */
export function InvestigationResults({
  entries,
  query,
  dense = false,
  className,
  "aria-label": ariaLabel = "Investigations",
}: {
  entries: InvestigationIndexEntry[];
  query?: string;
  dense?: boolean;
  className?: string;
  "aria-label"?: string;
}) {
  // Relative times read the wall clock, so they are rendered after mount
  // only; the server and first client render agree on an empty cell.
  const now = useNow();

  return (
    <div className={cn("min-w-0", className)}>
      <div
        aria-hidden
        className="hidden grid-cols-[minmax(0,1fr)_9rem_8rem_6.5rem] gap-4 border-b border-rule-quiet px-4 py-2 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-text-muted md:grid"
      >
        <span>Investigation</span>
        <span>Status</span>
        <span>Assessment</span>
        <span className="text-right">Updated</span>
      </div>
      <ul aria-label={ariaLabel} className="divide-y divide-rule-quiet">
        {entries.map((entry) => (
          <li key={`${entry.source}:${entry.id}`}>
            <Link
              href={entry.href}
              className={cn(
                "group grid grid-cols-1 gap-2 px-4 transition-colors duration-150 hover:bg-surface-hover focus-visible:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring md:grid-cols-[minmax(0,1fr)_9rem_8rem_6.5rem] md:items-center md:gap-4",
                dense ? "py-2.5" : "py-3.5",
              )}
            >
              <div className="flex min-w-0 flex-col gap-1">
                <div className="flex min-w-0 items-center gap-2">
                  <SourceTag source={entry.source} />
                  <span className="truncate font-mono text-xs text-text-muted">
                    <Highlight text={entry.id} query={query} />
                  </span>
                  {entry.services.length ? (
                    <span className="hidden truncate text-xs text-text-muted sm:inline">
                      · <Highlight text={entry.services.join(", ")} query={query} />
                    </span>
                  ) : null}
                </div>
                <span className="line-clamp-1 text-sm font-medium text-text-primary group-hover:text-text-primary">
                  <Highlight text={entry.title} query={query} />
                </span>
                {!dense && entry.summary && entry.summary !== entry.title ? (
                  <span className="line-clamp-1 text-xs text-text-muted">
                    <Highlight text={entry.summary} query={query} />
                  </span>
                ) : null}
              </div>
              <div className="flex flex-wrap items-center gap-2 md:block">
                <StatusBadge status={entry.badge.status} label={entry.badge.label} />
              </div>
              <AssessmentCell entry={entry} />
              <div className="flex items-center justify-between gap-2 font-mono text-xs text-text-muted md:justify-end">
                <span className="tabular-nums">
                  {entry.updatedAt ? (now !== null ? formatRelativeTime(entry.updatedAt, now) : "") : entry.source === "replay" ? "Accepted" : "—"}
                </span>
                <ArrowUpRight aria-hidden className="size-3.5 text-text-muted opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100" />
              </div>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

function AssessmentCell({ entry }: { entry: InvestigationIndexEntry }) {
  if (entry.source === "replay") {
    if (entry.evaluation === null) return <span className="text-xs text-text-muted">Not evaluated</span>;
    return (
      <span className="flex flex-col gap-0.5">
        <span className={cn("text-xs font-medium", entry.evaluation === "passed" ? "text-semantic-supported" : "text-semantic-failed")}>
          {entry.evaluation === "passed" ? "Evaluation passed" : "Evaluation failed"}
        </span>
        {entry.faultClassLabel ? <span className="line-clamp-1 text-[0.6875rem] text-text-muted">{entry.faultClassLabel}</span> : null}
      </span>
    );
  }
  const confidence = formatConfidence(entry.confidence);
  return (
    <span className="flex flex-col gap-0.5 text-xs">
      <span className={confidence ? "font-mono tabular-nums text-text-primary" : "text-text-muted"}>
        {confidence ? `${confidence} confidence` : "No hypothesis yet"}
      </span>
      {entry.severity ? <span className="text-[0.6875rem] text-text-muted">Severity {entry.severity}</span> : null}
    </span>
  );
}

/** Highlights each query term inside `text`, case-insensitively. */
export function Highlight({ text, query }: { text: string; query?: string }) {
  const terms = (query ?? "").toLowerCase().split(/\s+/).filter((term) => term.length > 1);
  if (terms.length === 0) return <>{text}</>;
  const pattern = new RegExp(`(${terms.map((term) => term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "ig");
  const parts = text.split(pattern);
  return (
    <>
      {parts.map((part, index) =>
        terms.includes(part.toLowerCase()) ? (
          <mark key={index} className="rounded-[2px] bg-text-primary/15 px-px text-text-primary">
            {part}
          </mark>
        ) : (
          <span key={index}>{part}</span>
        ),
      )}
    </>
  );
}

/** Skeleton rows that match the result row's geometry, so content does not
 * jump when data arrives. */
export function InvestigationResultsSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div role="status" aria-label="Loading investigations" className="divide-y divide-rule-quiet">
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} className="flex flex-col gap-2 px-4 py-3.5">
          <div className="h-3 w-40 animate-pulse rounded-sm bg-surface-hover" />
          <div className="h-3.5 w-3/4 animate-pulse rounded-sm bg-surface-hover/70" />
        </div>
      ))}
    </div>
  );
}
