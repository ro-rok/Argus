"use client";

import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { authorityStatusLabel, buildAuthorityAndRecovery } from "@/lib/homepage/authority-and-recovery";
import { MetaLabel, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { LoadingState, ErrorState } from "@/components/primitives/states";

const APPROVED_INCIDENT_ID = "REAL-INC-001";
const ESCALATED_INCIDENT_ID = "REAL-INC-003";

/**
 * Chapter 06. The Human Authority Boundary, shown through the two terminal
 * states the accepted corpus actually produced at the same gate:
 * REAL-INC-001 was approved; REAL-INC-003 was escalated with no approval
 * even requested.
 *
 * Deliberately not a green success control. The boundary is drawn as a rule
 * the page's composition stops at, and the two outcomes sit on the far side
 * of it as equal, quiet records. Approval here is a real decision point,
 * not a confirmation dialog on the way to something the system had already
 * decided to do.
 */
export function AuthorityBoundarySection() {
  const approved = useShowcaseIncident(APPROVED_INCIDENT_ID);
  const escalated = useShowcaseIncident(ESCALATED_INCIDENT_ID);
  const { isEngineering } = usePresentationMode();

  if (approved.replayQuery.isLoading || escalated.replayQuery.isLoading) {
    return <LoadingState label="Loading approval records" />;
  }
  if (!approved.replayQuery.data || !escalated.replayQuery.data) {
    return (
      <ErrorState description="The approval records for the accepted incidents could not be loaded right now." />
    );
  }

  const result = buildAuthorityAndRecovery([approved.replayQuery.data, escalated.replayQuery.data]);
  if (!result.available) {
    return <ErrorState description={result.reason} />;
  }

  return (
    <div className="flex flex-col">
      {/* The boundary itself. A rule the reader has to cross, not a button. */}
      <div className="flex items-center gap-4" aria-hidden="true">
        <span className="h-px flex-1 bg-semantic-human" />
        <span className="font-mono text-annotation uppercase tracking-[0.22em] text-semantic-human">
          human authority boundary
        </span>
        <span className="h-px flex-1 bg-semantic-human" />
      </div>

      <ol className="mt-10 grid gap-px border border-rule-standard bg-rule-quiet sm:grid-cols-2">
        {result.value.outcomes.map((outcome) => (
          <li key={outcome.incidentId} className="flex flex-col bg-surface-field p-6 sm:p-8">
            <div className="flex items-baseline justify-between gap-4">
              <IdentifierLabel className="text-text-secondary">{outcome.incidentId}</IdentifierLabel>
              <span className="font-mono text-annotation uppercase tracking-[0.14em] text-semantic-human">
                {outcome.status}
              </span>
            </div>
            <MetaLabel
              as="p"
              className="mt-4 text-base font-medium normal-case tracking-normal text-text-primary"
            >
              {authorityStatusLabel(outcome.status)}
            </MetaLabel>
            <Caption className="mt-2">{outcome.title}</Caption>
            {outcome.detail ? <Caption className="mt-3 text-text-muted">{outcome.detail}</Caption> : null}
            {isEngineering ? (
              <IdentifierLabel className="mt-4 block break-words">
                {outcome.eventId} · {outcome.summary}
              </IdentifierLabel>
            ) : null}
          </li>
        ))}
      </ol>

      <Caption className="mt-6 max-w-[60ch]">
        Both are real terminal states of the same gate. In neither case did ARGUS execute a remediation on its
        own authority, and remediation in the accepted corpus runs against simulated infrastructure only.
      </Caption>
    </div>
  );
}
