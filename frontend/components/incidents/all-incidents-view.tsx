"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { CardTitle, Display, MetaLabel, Body, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { UnavailableState } from "@/components/status/unavailable-state";
import { StatusBadge } from "@/components/status/status-badge";
import { LifecycleBadge } from "@/components/theater/lifecycle-badge";
import { SourceAuthority } from "@/components/lab/source-authority";
import { EngineeringTakeaway } from "@/components/lab/engineering-takeaway";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useIncidentCorpus } from "@/lib/hooks/use-incident-corpus";
import type { IncidentCorpusEntry } from "@/lib/incidents/corpus";
import type { LifecycleStatus } from "@/lib/investigation/projection-types";

/** M10.7: "All Incidents", the editorial index of the five accepted real
 * incidents. Not a dense operational table: each incident is presented with
 * what happened, what ARGUS concluded, and whether that conclusion was
 * semantically supported, then links straight into the existing
 * Investigation Theater. Every field is read from `IncidentCorpusEntry`;
 * nothing here is computed beyond direct formatting. */

const KNOWN_LIFECYCLE_STATUSES: readonly LifecycleStatus[] = ["idle", "starting", "running", "completed", "escalated", "failed", "cancelled", "unknown"];

function toLifecycleStatus(raw: string | null): LifecycleStatus {
  if (raw && (KNOWN_LIFECYCLE_STATUSES as readonly string[]).includes(raw)) return raw as LifecycleStatus;
  return "unknown";
}

function IncidentEntryCard({ entry, isEngineering }: { entry: IncidentCorpusEntry; isEngineering: boolean }) {
  return (
    <article className="flex flex-col gap-4 py-8">
      <div className="flex flex-wrap items-center gap-2">
        <IdentifierLabel className="text-sm">{entry.incidentId}</IdentifierLabel>
        <LifecycleBadge status={toLifecycleStatus(entry.argusFinalStatus)} />
        {entry.faultClass.available ? <StatusBadge status="observed" label={entry.faultClass.value.label} /> : null}
        {entry.investigationGeneration.available ? (
          <span className="font-mono text-xs uppercase tracking-wide text-text-muted">
            Generation {entry.investigationGeneration.value.position} of {entry.investigationGeneration.value.total}
          </span>
        ) : null}
      </div>

      <CardTitle as="h3" className="text-xl">
        {entry.title}
      </CardTitle>
      <Body className="text-sm">{entry.subtitle}</Body>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-1">
          <MetaLabel className="text-[0.65rem]">What ARGUS concluded</MetaLabel>
          {entry.rootCauseComponent.available && entry.failureMechanism.available ? (
            <Body className="text-sm">
              Root cause: {entry.rootCauseComponent.value}. Mechanism: {entry.failureMechanism.value}.
            </Body>
          ) : (
            <UnavailableState variant="inline" reason="No comparison entry exists for this incident's conclusion." />
          )}
        </div>
        <div className="flex flex-col gap-1">
          <MetaLabel className="text-[0.65rem]">Was the conclusion semantically supported?</MetaLabel>
          {entry.semanticGroundingStatus.available ? (
            <StatusBadge status={entry.semanticGroundingStatus.value} />
          ) : (
            <UnavailableState variant="inline" reason="No semantic-grounding falsification report exists for this incident." />
          )}
        </div>
      </div>

      {isEngineering ? (
        <div className="flex flex-col gap-3 rounded-lg border border-border-subtle bg-surface p-4">
          <div className="flex flex-wrap items-center gap-3">
            <MetaLabel className="text-[0.65rem]">Structural grounding</MetaLabel>
            {entry.structuralGroundingResult.available ? (
              <StatusBadge status={entry.structuralGroundingResult.value ? "supported" : "failed"} label={entry.structuralGroundingResult.value ? "Structurally grounded" : "Structurally invalid"} />
            ) : (
              <UnavailableState variant="inline" reason="No comparison entry exists for this incident's grounding result." />
            )}
            {entry.zeroMatchEvidenceCited.available && entry.zeroMatchEvidenceCited.value ? (
              <span className="font-mono text-xs uppercase tracking-wide text-semantic-failed">Cited zero match evidence as support</span>
            ) : null}
          </div>
          <Caption className="font-mono">
            Scenario {entry.scenarioId} · Services: {entry.services.join(", ")} · Tags: {entry.tags.join(", ")}
          </Caption>
          <ul className="flex flex-col gap-1">
            {entry.knownLimitations.map((limitation, index) => (
              <li key={index} className="text-xs text-text-muted">
                {limitation}
              </li>
            ))}
          </ul>
          <SourceAuthority info={entry.sourceAuthority} />
        </div>
      ) : null}

      <Link
        href={entry.theaterHref}
        className="group inline-flex w-fit items-center gap-1.5 font-mono text-xs uppercase tracking-wide text-text-secondary transition-colors hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
      >
        Open investigation
        <ArrowRight className="size-3 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
      </Link>
    </article>
  );
}

export function AllIncidentsView() {
  const { isLoading, isError, results } = useIncidentCorpus();
  const { isEngineering } = usePresentationMode();

  if (isLoading) return <LoadingState label="Loading the accepted incident corpus…" />;
  if (isError) return <ErrorState description="Could not load the accepted showcase incident corpus." />;

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-col gap-3 pb-6">
        <Display as="h2" className="text-2xl sm:text-3xl">
          Five real chaos incidents, investigated end to end.
        </Display>
        <Body className="text-sm">
          Every entry below is a real, already accepted investigation replay: real chaos faults, real Prometheus metrics, real structured logs. Open any incident to inspect the exact same
          Investigation Theater used for a live investigation.
        </Body>
      </div>

      <div className="flex flex-col divide-y divide-border-subtle border-t border-border-subtle">
        {results.map((result) =>
          result.status === "available" ? (
            <IncidentEntryCard key={result.entry.incidentId} entry={result.entry} isEngineering={isEngineering} />
          ) : (
            <div key={result.incidentId} className="py-8">
              <IdentifierLabel className="text-sm">{result.incidentId}</IdentifierLabel>
              <UnavailableState reason={result.reason} className="mt-2" />
            </div>
          ),
        )}
      </div>

      <EngineeringTakeaway>
        Every incident here is drawn from the showcase manifest&rsquo;s accepted incident set, exactly five, no synthetic or placeholder entries. Where a field is not backed by an accepted artifact,
        this page shows that honestly instead of filling it in.
      </EngineeringTakeaway>
    </div>
  );
}
