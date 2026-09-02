"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { CardTitle, Display, MetaLabel, Body, CompactBody, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { UnavailableState } from "@/components/status/unavailable-state";
import { StatusBadge } from "@/components/status/status-badge";
import { LifecycleBadge } from "@/components/theater/lifecycle-badge";
import { SourceAuthority } from "@/components/lab/source-authority";
import { EngineeringTakeaway } from "@/components/lab/engineering-takeaway";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useHasMounted } from "@/lib/hooks/use-has-mounted";
import { useIncidentCorpus } from "@/lib/hooks/use-incident-corpus";
import type { IncidentCorpusEntry } from "@/lib/incidents/corpus";
import type { LifecycleStatus } from "@/lib/investigation/projection-types";

/**
 * M10.7 / Phase 5: "All Incidents", the indexed record of the five accepted
 * real incidents. Not a grid of cards and not a dense analytics table: each
 * incident is one ruled record showing what happened, what ARGUS concluded,
 * and whether that conclusion held up, then a direct link into the existing
 * Investigation Theater. Engineering mode expands each record inline with a
 * rule-bounded detail block (never a nested card). Every field is read from
 * `IncidentCorpusEntry`; nothing here is computed beyond direct formatting.
 */

const KNOWN_LIFECYCLE_STATUSES: readonly LifecycleStatus[] = ["idle", "starting", "running", "completed", "escalated", "failed", "cancelled", "unknown"];

function toLifecycleStatus(raw: string | null): LifecycleStatus {
  if (raw && (KNOWN_LIFECYCLE_STATUSES as readonly string[]).includes(raw)) return raw as LifecycleStatus;
  return "unknown";
}

function IncidentRecord({ entry, index, isEngineering }: { entry: IncidentCorpusEntry; index: number; isEngineering: boolean }) {
  return (
    <li className="flex flex-col gap-4 py-7">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="font-mono text-xs tabular-nums text-text-muted">{String(index + 1).padStart(2, "0")}</span>
        <IdentifierLabel className="text-sm">{entry.incidentId}</IdentifierLabel>
        <CardTitle as="h3" className="text-lg">
          {entry.title}
        </CardTitle>
      </div>
      <CompactBody className="max-w-3xl">{entry.subtitle}</CompactBody>

      <div className="flex flex-wrap items-center gap-2">
        <LifecycleBadge status={toLifecycleStatus(entry.argusFinalStatus)} />
        {entry.faultClass.available ? <StatusBadge status="observed" label={entry.faultClass.value.label} /> : null}
        {entry.investigationGeneration.available ? (
          <span className="font-mono text-xs uppercase tracking-wide text-text-muted">
            Generation {entry.investigationGeneration.value.position} of {entry.investigationGeneration.value.total}
          </span>
        ) : null}
      </div>

      <dl className="grid grid-cols-1 gap-x-10 gap-y-3 sm:grid-cols-2">
        <div className="flex flex-col gap-1">
          <dt>
            <MetaLabel className="text-[0.65rem]">What ARGUS concluded</MetaLabel>
          </dt>
          <dd>
            {entry.rootCauseComponent.available && entry.failureMechanism.available ? (
              <Body className="text-sm">
                Root cause: {entry.rootCauseComponent.value}. Mechanism: {entry.failureMechanism.value}.
              </Body>
            ) : (
              <UnavailableState variant="inline" reason="No comparison entry exists for this incident's conclusion." />
            )}
          </dd>
        </div>
        <div className="flex flex-col gap-1">
          <dt>
            <MetaLabel className="text-[0.65rem]">Was the conclusion semantically supported?</MetaLabel>
          </dt>
          <dd>
            {entry.semanticGroundingStatus.available ? (
              <StatusBadge status={entry.semanticGroundingStatus.value} />
            ) : (
              <UnavailableState variant="inline" reason="No semantic-grounding falsification report exists for this incident." />
            )}
          </dd>
        </div>
      </dl>

      {isEngineering ? (
        <div className="flex flex-col gap-3 border-l-2 border-rule-emphasized pl-4">
          <div className="flex flex-wrap items-center gap-3">
            <MetaLabel className="text-[0.65rem]">Structural grounding (V2)</MetaLabel>
            {entry.structuralGroundingResult.available ? (
              <StatusBadge
                status={entry.structuralGroundingResult.value ? "supported" : "failed"}
                label={entry.structuralGroundingResult.value ? "Structurally grounded" : "Structurally invalid"}
              />
            ) : (
              <UnavailableState variant="inline" reason="No comparison entry exists for this incident's grounding result." />
            )}
            {entry.zeroMatchEvidenceCited.available && entry.zeroMatchEvidenceCited.value ? (
              <span className="font-mono text-xs uppercase tracking-wide text-semantic-failed">Cited zero match evidence as support</span>
            ) : null}
          </div>
          <Caption className="font-mono">
            Scenario {entry.scenarioId} &middot; Services: {entry.services.join(", ")} &middot; Tags: {entry.tags.join(", ")}
          </Caption>
          {entry.knownLimitations.length > 0 ? (
            <ul className="flex flex-col gap-1">
              {entry.knownLimitations.map((limitation, limitationIndex) => (
                <li key={limitationIndex} className="text-xs text-text-muted">
                  {limitation}
                </li>
              ))}
            </ul>
          ) : null}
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
    </li>
  );
}

export function AllIncidentsView() {
  const hasMounted = useHasMounted();
  const { isLoading, isError, results } = useIncidentCorpus();
  const { isEngineering } = usePresentationMode();

  if (!hasMounted || isLoading) return <LoadingState label="Loading the accepted incident corpus…" />;
  if (isError) return <ErrorState description="Could not load the accepted showcase incident corpus." />;

  const recordIndexById = new Map<string, number>();
  for (const result of results) {
    if (result.status === "available") recordIndexById.set(result.entry.incidentId, recordIndexById.size);
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-3">
        <Display as="h2" className="text-2xl sm:text-3xl">
          Five real chaos incidents, investigated end to end.
        </Display>
        <Body className="max-w-2xl text-sm">
          Every entry below is a real, already accepted investigation replay: real chaos faults, real Prometheus metrics, real
          structured logs. Open any incident to inspect the exact same Investigation Theater used for a live investigation.
        </Body>
      </div>

      <ol className="flex flex-col divide-y divide-rule-standard border-y border-rule-standard">
        {results.map((result) => {
          if (result.status === "available") {
            return (
              <IncidentRecord
                key={result.entry.incidentId}
                entry={result.entry}
                index={recordIndexById.get(result.entry.incidentId) ?? 0}
                isEngineering={isEngineering}
              />
            );
          }
          return (
            <li key={result.incidentId} className="py-7">
              <IdentifierLabel className="text-sm">{result.incidentId}</IdentifierLabel>
              <UnavailableState reason={result.reason} className="mt-2" />
            </li>
          );
        })}
      </ol>

      <EngineeringTakeaway>
        Every incident here is drawn from the showcase manifest&rsquo;s accepted incident set, exactly five, no synthetic or placeholder entries. Where a field is not backed by an accepted artifact,
        this page shows that honestly instead of filling it in.
      </EngineeringTakeaway>
    </div>
  );
}
