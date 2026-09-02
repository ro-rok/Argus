"use client";

import Link from "next/link";
import { CardTitle, Display, MetaLabel, Body, CompactBody, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { UnavailableState } from "@/components/status/unavailable-state";
import { StatusBadge } from "@/components/status/status-badge";
import { EngineeringTakeaway } from "@/components/lab/engineering-takeaway";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useHasMounted } from "@/lib/hooks/use-has-mounted";
import { useFaultClassesCorpus } from "@/lib/hooks/use-incident-corpus";
import type { FaultClassEntry } from "@/lib/incidents/corpus";

/** M10.7 / Phase 5: "Fault Classes", REAL-INC-003, 004, and 005, three
 * genuinely different real chaos fault classes exercised against the same
 * investigation system. Not a ranking: a hard dependency outage, a
 * downstream latency/timeout degradation, and a resource pressure/
 * saturation fault stress ARGUS differently, and REAL-INC-005's wrong
 * mechanism (right service, wrong failure mode, cited on zero match
 * evidence) is shown in full, never softened or hidden. Ruled records, no
 * nested cards. */

function FaultClassRecord({ entry, isEngineering }: { entry: FaultClassEntry; isEngineering: boolean }) {
  const mechanismIsUnsupported = entry.semanticGroundingStatus.available && entry.semanticGroundingStatus.value !== "supported";
  const citedZeroMatch = entry.zeroMatchEvidenceCited.available && entry.zeroMatchEvidenceCited.value;

  return (
    <li className="flex flex-col gap-4 py-7">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <IdentifierLabel className="text-sm">{entry.incidentId}</IdentifierLabel>
        <CardTitle as="h3" className="text-lg">
          {entry.title}
        </CardTitle>
      </div>
      <CompactBody className="max-w-3xl">{entry.subtitle}</CompactBody>

      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge status="observed" label={entry.faultClassLabel} />
        <StatusBadge status={entry.v3OverallResult ? "supported" : "insufficient"} label={entry.v3OverallResult ? "Full V3 pass" : "Partial V3 pass"} />
      </div>

      <dl className="grid grid-cols-1 gap-x-10 gap-y-3 sm:grid-cols-2">
        <div className="flex flex-col gap-1">
          <dt>
            <MetaLabel className="text-[0.65rem]">Root cause component</MetaLabel>
          </dt>
          <dd>
            <Body className="text-sm">{entry.rootCauseComponent}</Body>
          </dd>
        </div>
        <div className="flex flex-col gap-1">
          <dt>
            <MetaLabel className="text-[0.65rem]">Failure mechanism asserted</MetaLabel>
          </dt>
          <dd className={mechanismIsUnsupported ? "text-sm font-medium text-semantic-failed" : "text-sm text-text-secondary"}>
            {entry.failureMechanism}
          </dd>
        </div>
      </dl>

      <div className="flex flex-wrap items-start gap-x-10 gap-y-3 border-l-2 border-rule-standard pl-4">
        <div className="flex flex-col gap-1">
          <MetaLabel className="text-[0.65rem] text-text-muted">Structural grounding (V2)</MetaLabel>
          <StatusBadge status={entry.structuralGroundingResult ? "supported" : "failed"} label={entry.structuralGroundingResult ? "Structurally grounded" : "Structurally invalid"} />
        </div>
        <div className="flex flex-col gap-1">
          <MetaLabel className="text-[0.65rem] text-text-muted">Semantic grounding (V3)</MetaLabel>
          {entry.semanticGroundingStatus.available ? (
            <StatusBadge status={entry.semanticGroundingStatus.value} />
          ) : (
            <UnavailableState variant="inline" reason="No V3 semantic-grounding falsification report exists for this incident." />
          )}
        </div>
        {citedZeroMatch ? (
          <div className="flex flex-col gap-1">
            <MetaLabel className="text-[0.65rem] text-semantic-failed">Known failure</MetaLabel>
            <span className="max-w-xs text-xs text-semantic-failed">Cited a search that returned zero matches as support for this mechanism, structurally valid, semantically a non sequitur.</span>
          </div>
        ) : null}
      </div>

      {isEngineering ? (
        <Caption className="font-mono">
          Scenario {entry.scenarioId} &middot; Symptom component: {entry.symptomComponent} &middot; Overall pass: {String(entry.overallPass)}
        </Caption>
      ) : null}

      <Link
        href={entry.theaterHref}
        className="inline-flex w-fit font-mono text-xs uppercase tracking-wide text-text-secondary transition-colors hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
      >
        Open {entry.incidentId} investigation
      </Link>
    </li>
  );
}

export function FaultClassesView() {
  const hasMounted = useHasMounted();
  const { isLoading, isError, data } = useFaultClassesCorpus();
  const { isEngineering } = usePresentationMode();

  if (!hasMounted || isLoading) return <LoadingState label="Loading the fault class comparison…" />;
  if (isError) return <ErrorState description="Could not load the multi-scenario fault class comparison." />;
  if (!data.available) return <UnavailableState reason={data.reason} />;

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-3">
        <Display as="h2" className="text-2xl sm:text-3xl">
          A system that handles one fault class well can still fail on another.
        </Display>
        <Body className="max-w-2xl text-sm">
          REAL-INC-003 is a fully passing hard dependency outage diagnosis. REAL-INC-004 shows the same symptom and root cause split holding up against a new fault class, downstream latency and
          timeout degradation, with an imprecise mechanism wording. REAL-INC-005 shows the same investigation system get the right service and the wrong mechanism on resource pressure and
          saturation, citing zero match evidence as if it were support. That contradiction is shown here in full.
        </Body>
      </div>

      <ol className="flex flex-col divide-y divide-rule-standard border-y border-rule-standard">
        {data.value.map((entry) => (
          <FaultClassRecord key={entry.incidentId} entry={entry} isEngineering={isEngineering} />
        ))}
      </ol>

      <EngineeringTakeaway>
        REAL-INC-005&rsquo;s failure_mechanism was structurally grounded (V2) and semantically unsupported (V3): a real, accepted contradiction between two different kinds of validation, not a
        resolved success story. The Failure Analysis tab in the Lab traces the exact chain that produced it.
      </EngineeringTakeaway>
    </div>
  );
}
