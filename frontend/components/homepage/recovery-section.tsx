"use client";

import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { buildAuthorityAndRecovery } from "@/lib/homepage/authority-and-recovery";
import { RECOVERY } from "@/lib/motion/homepage-choreography";
import { MetaLabel, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { DrawRule, Fade, Rise } from "@/components/motion/reveal";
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
 *
 * Phase 8 put that distance into the motion as well as the layout. The
 * action decision arrives first. Then there is a real, deliberate pause.
 * Then the verification column's own rule draws and its record arrives, and
 * only afterwards the count of how many events separated them. The reader
 * experiences the separation before they read about it.
 *
 * What is deliberately absent is as important as what is present: there is
 * NO connector, no travelling mark, and no motion of any kind running from
 * the action column into the verification column. An animation joining them
 * would assert that the action produced the recovery, which is precisely the
 * inference the accepted corpus refuses to support.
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
            <li key={recovery.incidentId} className="border-b border-rule-quiet py-6">
              <Fade beat={RECOVERY.identifier} as="div">
                <IdentifierLabel className="text-text-secondary">{recovery.incidentId}</IdentifierLabel>
              </Fade>

              <div className="mt-4 grid gap-6 sm:grid-cols-2">
                <Rise beat={RECOVERY.action} className="min-w-0">
                  <MetaLabel as="p" className="text-text-muted">
                    Action decision
                  </MetaLabel>
                  <p className="mt-2 text-sm text-text-secondary">{outcome.title}</p>
                  <Caption className="mt-1">actor &middot; {outcome.actor ?? "unrecorded"}</Caption>
                </Rise>

                {/* Arrives separately, and visibly later. The gap between
                    this and the column beside it is chapter 07's argument. */}
                <div className="relative min-w-0 pl-5">
                  <DrawRule
                    beat={RECOVERY.verificationRule}
                    axis="y"
                    className="absolute left-0 top-0 h-full w-px bg-semantic-supported/40"
                  />
                  <Rise beat={RECOVERY.verification}>
                    <MetaLabel as="p" className="text-semantic-supported">
                      Recovery verification
                    </MetaLabel>
                    <p className="mt-2 text-sm text-text-secondary">{recovery.title}</p>
                  </Rise>
                  <Fade beat={RECOVERY.distance}>
                    <Caption className="mt-1">
                      actor &middot; {recovery.actor ?? "unrecorded"}
                      {recovery.eventsAfterBoundary !== null
                        ? ` · ${recovery.eventsAfterBoundary} event${recovery.eventsAfterBoundary === 1 ? "" : "s"} after the decision`
                        : null}
                    </Caption>
                    {isEngineering ? (
                      <IdentifierLabel className="mt-2 block break-words">{recovery.summary}</IdentifierLabel>
                    ) : null}
                  </Fade>
                </div>
              </div>
            </li>
          );
        })}
      </ol>

      <Fade beat={RECOVERY.caption} className="max-w-[62ch]">
        <Caption>
          Recovery in the accepted corpus is recorded by{" "}
          {recoveryActors.length > 0 ? recoveryActors.join(", ") : "a separate actor"} &mdash; not by the agent whose
          hypothesis is under test &mdash; and carries its own pre- and post-restoration preflight result. An
          investigation that ends in escalation can still be followed by a verified recovery, and a proposed
          action is never itself evidence that anything got better.
        </Caption>
      </Fade>
    </div>
  );
}
