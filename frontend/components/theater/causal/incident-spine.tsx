import type { ReactNode } from "react";
import { MetaLabel, PageTitle } from "@/components/primitives/typography";
import type { IncidentPresentationProjection } from "@/lib/investigation/projection-types";
import { LifecycleBadge } from "../lifecycle-badge";
import { cn } from "@/lib/utils";

/**
 * Phase 2 Incident Spine: the compact identity/context band at the top of
 * the Investigation Theater. It stays a `<header>` element (the temporal
 * integrity test reads it as the `banner` landmark, and the browser specs
 * scope lifecycle/transport assertions to `header`), and it keeps every
 * authoritative text node the previous stacked header exposed:
 *   - source ("Live investigation" / "Showcase replay")
 *   - "Historical investigation state" / "Investigation state"
 *   - the `LifecycleBadge` (the ONLY lifecycle label in the Theater)
 *   - "Connection: <state>" for live sources
 * It adds only a non-authoritative as-of / latest position chip, which is a
 * restatement of the observation frontier, never a second lifecycle signal.
 */
export function IncidentSpine({
  projection,
  isHistorical,
  connectionStateLabel,
  asOfLabel,
  children,
  className,
}: {
  projection: IncidentPresentationProjection;
  isHistorical: boolean;
  /** Pre-resolved transport label, e.g. "Live". Live sources only. */
  connectionStateLabel: string | null;
  /** e.g. "As of seq 14" or "Latest available · seq 30". Restates the
   * frontier; carries no lifecycle meaning. */
  asOfLabel: string | null;
  /** Slot for the surface tablist so it reads as part of the spine. */
  children?: ReactNode;
  className?: string;
}) {
  return (
    <header className={cn("flex flex-col gap-4 border-b border-rule-standard pb-5", className)}>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <MetaLabel>{projection.source === "live" ? "Live investigation" : "Showcase replay"}</MetaLabel>
        <span aria-hidden className="text-rule-emphasized">·</span>
        <MetaLabel>{isHistorical ? "Historical investigation state" : "Investigation state"}</MetaLabel>
        <LifecycleBadge status={projection.lifecycleStatus} />
        {connectionStateLabel ? (
          <span role="status" className="font-mono text-xs text-text-muted">
            Connection: {connectionStateLabel}
          </span>
        ) : null}
        {asOfLabel ? (
          <span className="ml-auto font-mono text-[0.6875rem] uppercase tracking-[0.1em] text-text-secondary">
            {asOfLabel}
          </span>
        ) : null}
      </div>

      <div className="flex flex-col gap-2">
        <PageTitle className="text-section-title sm:text-page-title">{projection.title}</PageTitle>
        {projection.subtitle.available ? (
          <p className="text-sm text-text-secondary">{projection.subtitle.value}</p>
        ) : null}
        {projection.narrativeSummary.available ? (
          <p className="max-w-3xl text-sm text-text-muted">{projection.narrativeSummary.value}</p>
        ) : null}
      </div>

      {children}
    </header>
  );
}
