"use client";

import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { buildCausalClaim } from "@/lib/homepage/causal-claim";
import { MetaLabel, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { ContaminationNotice } from "@/components/incidents/contamination-notice";

const INCIDENT_ID = "REAL-INC-003";

/**
 * Chapter 04. REAL-INC-003's accepted Causal Hypothesis V3, as five real
 * structured dimensions rather than a paragraph of prose. Each dimension
 * names the evidence it cites.
 *
 * This is the setup for chapter 05: every row here looks like proof, and by
 * the structural contract every row *is* correctly grounded. Chapter 05 then
 * shows what that guarantee does and does not buy.
 *
 * Story mode reads the claim. Engineering mode additionally reveals the
 * evidence IDs and the verbatim structural grounding status -- the same
 * facts, at two densities, never two different truths.
 */
export function CausalClaimSection() {
  const { replayQuery } = useShowcaseIncident(INCIDENT_ID);
  const { isEngineering } = usePresentationMode();

  if (replayQuery.isLoading) {
    return <LoadingState label="Loading causal hypothesis" />;
  }
  if (replayQuery.isError || !replayQuery.data) {
    return <ErrorState description={`${INCIDENT_ID}'s showcase replay could not be loaded right now.`} />;
  }

  const claimResult = buildCausalClaim(replayQuery.data);
  if (!claimResult.available) {
    return <ErrorState description={claimResult.reason} />;
  }
  const claim = claimResult.value;

  return (
    <div className="flex flex-col gap-6">
      <ContaminationNotice incidentId={INCIDENT_ID} />
      <dl className="border-t border-rule-standard">
        {claim.fields.map((field) => (
          <div
            key={field.name}
            className="grid gap-2 border-b border-rule-quiet py-5 sm:grid-cols-[minmax(0,11rem)_minmax(0,1fr)] sm:gap-6"
          >
            <dt>
              <MetaLabel as="span" className="text-text-muted">
                {field.label}
              </MetaLabel>
            </dt>
            <dd className="min-w-0">
              <p className="text-base text-text-primary">{field.value}</p>
              {isEngineering ? (
                <ul className="mt-2 flex flex-col gap-1">
                  {field.evidenceIds.map((evidenceId) => (
                    <li key={evidenceId} className="min-w-0">
                      <IdentifierLabel className="block break-all">cites {evidenceId}</IdentifierLabel>
                    </li>
                  ))}
                </ul>
              ) : (
                <Caption className="mt-1">
                  {field.evidenceIds.length === 1
                    ? "Cites 1 evidence record"
                    : `Cites ${field.evidenceIds.length} evidence records`}
                </Caption>
              )}
              {field.uncertainty !== null ? (
                <Caption className="mt-1">uncertainty · {field.uncertainty}</Caption>
              ) : null}
            </dd>
          </div>
        ))}
      </dl>

      <p className="font-mono text-annotation text-text-muted">
        {claim.incidentId} · {claim.eventId} · {claim.title}
        {isEngineering && claim.groundingStatusRaw ? ` · ${claim.groundingStatusRaw}` : null}
      </p>
    </div>
  );
}
