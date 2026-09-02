"use client";

import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { buildAuthorityAndRecovery } from "@/lib/homepage/authority-and-recovery";
import { MetaLabel, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { LoadingState, ErrorState } from "@/components/primitives/states";

const APPROVED_INCIDENT_ID = "REAL-INC-001";
const ESCALATED_INCIDENT_ID = "REAL-INC-003";

/**
 * Chapter 07. Action and recovery are two records, not one.
 *
 * The accepted transcripts already draw this line: the approval decision and
 * the recovery record are separate events, several sequence steps apart,
 * written by different actors. REAL-INC-003's own recovery summary says the
 * restoration is "independent of the agent's escalation outcome" -- the
 * incident recovered even though the agent was never approved to act.
 *
 * So this chapter shows the distance between the two events rather than a
 * resolved badge. Nothing here is a success animation.
 */
export function RecoverySection() {
  const approved = useShowcaseIncident(APPROVED_INCIDENT_ID);
  const escalated = useShowcaseIncident(ESCALATED_INCIDENT_ID);
  const { isEngineering } = usePresentationMode();

  if (approved.replayQuery.isLoading || escalated.replayQuery.isLoading) {
    return <LoadingState label="Loading recovery records" />;
  }
  if (!approved.replayQuery.data || !escalated.replayQuery.data) {
    return <ErrorState description="The recovery records could not be loaded right now." />;
  }

  const result = buildAuthorityAndRecovery([approved.replayQuery.data, escalated.replayQuery.data]);
  if (!result.available) {
    return <ErrorState description={result.reason} />;
  }
  const { outcomes, recoveries, recoveryActors } = result.value;

  return (
    <div className="flex flex-col gap-8">
      <ol className="flex flex-col border-t border-rule-standard">
        {recoveries.map((recovery, index) => {
          const outcome = outcomes[index];
          return (
            <li
              key={recovery.incidentId}
              className="border-b border-rule-quiet py-6"
            >
              <IdentifierLabel className="text-text-secondary">{recovery.incidentId}</IdentifierLabel>

              <div className="mt-4 grid gap-6 sm:grid-cols-2">
                <div className="min-w-0">
                  <MetaLabel as="p" className="text-text-muted">
                    Action decision
                  </MetaLabel>
                  <p className="mt-2 text-sm text-text-secondary">{outcome.title}</p>
                  <Caption className="mt-1">actor · {outcome.actor ?? "unrecorded"}</Caption>
                </div>

                <div className="min-w-0 border-l border-semantic-supported/40 pl-5">
                  <MetaLabel as="p" className="text-semantic-supported">
                    Recovery verification
                  </MetaLabel>
                  <p className="mt-2 text-sm text-text-secondary">{recovery.title}</p>
                  <Caption className="mt-1">
                    actor · {recovery.actor ?? "unrecorded"}
                    {recovery.eventsAfterBoundary !== null
                      ? ` · ${recovery.eventsAfterBoundary} event${recovery.eventsAfterBoundary === 1 ? "" : "s"} after the decision`
                      : null}
                  </Caption>
                  {isEngineering ? (
                    <IdentifierLabel className="mt-2 block break-words">{recovery.summary}</IdentifierLabel>
                  ) : null}
                </div>
              </div>
            </li>
          );
        })}
      </ol>

      <div className="max-w-[62ch]">
        <Caption>
          Recovery in the accepted corpus is recorded by{" "}
          {recoveryActors.length > 0 ? recoveryActors.join(", ") : "a separate actor"} -- not by the agent whose
          hypothesis is under test -- and carries its own pre- and post-restoration preflight result. An
          investigation that ends in escalation can still be followed by a verified recovery, and a proposed
          action is never itself evidence that anything got better.
        </Caption>
      </div>
    </div>
  );
}
