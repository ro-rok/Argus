"use client";

import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { authorityStatusLabel, buildAuthorityAndRecovery } from "@/lib/homepage/authority-and-recovery";
import { AUTHORITY } from "@/lib/motion/homepage-choreography";
import { MetaLabel, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { DrawRule, Fade, Rise } from "@/components/motion/reveal";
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
 *
 * Phase 8 made the boundary a thing that HAPPENS rather than a thing that is
 * already drawn. It closes outward from its own label across the full width
 * of the composition, and nothing else in the chapter arrives until it has.
 * The order is the argument: the limit exists first, and only then are there
 * outcomes on the far side of it.
 *
 * Two rules govern this chapter's motion and both are about honesty rather
 * than taste:
 *
 *  - Nothing ever crosses the boundary. No mark travels through it, and no
 *    motion originates on the system's side and terminates on the human's.
 *    A crossing would be an animation asserting an authority ARGUS does not
 *    have.
 *  - The approved outcome and the escalated outcome share one beat, one
 *    duration and one treatment. Giving approval a warmer or more
 *    triumphant entrance would editorialise a corpus in which escalation is
 *    an equally correct result of a human deciding.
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
      {/* The boundary itself. A rule the reader has to cross, not a button.
          It draws outward from the label in both directions at once, so the
          limit reads as closing across the whole width rather than as one
          more line arriving from the left. */}
      <div className="flex items-center gap-4" aria-hidden="true">
        <DrawRule
          beat={AUTHORITY.boundary}
          className="h-px flex-1 bg-semantic-human"
          style={{ transformOrigin: "right center" }}
        />
        <Fade
          beat={AUTHORITY.boundaryLabel}
          as="span"
          className="font-mono text-annotation uppercase tracking-[0.22em] text-semantic-human"
        >
          human authority boundary
        </Fade>
        <DrawRule beat={AUTHORITY.boundary} className="h-px flex-1 bg-semantic-human" />
      </div>

      <ol className="mt-10 grid gap-px border border-rule-standard bg-rule-quiet sm:grid-cols-2">
        {result.value.outcomes.map((outcome) => (
          <li key={outcome.incidentId} className="flex flex-col bg-surface-field">
            {/* One beat for both outcomes, on purpose. See the note above. */}
            <Rise beat={AUTHORITY.outcome} className="flex h-full flex-col p-6 sm:p-8">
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
                  {outcome.eventId} &middot; {outcome.summary}
                </IdentifierLabel>
              ) : null}
            </Rise>
          </li>
        ))}
      </ol>

      <Fade beat={AUTHORITY.note} className="mt-6 max-w-[60ch]">
        <Caption>
          Both are real terminal states of the same gate. In neither case did ARGUS execute a remediation on its
          own authority, and remediation in the accepted corpus runs against simulated infrastructure only.
        </Caption>
      </Fade>
    </div>
  );
}
