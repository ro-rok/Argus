"use client";

import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { MetaLabel, Caption } from "@/components/primitives/typography";
import { LoadingState, ErrorState } from "@/components/primitives/states";

const INCIDENT_ID = "REAL-INC-003";
const ALERT_EVENT_ID = "evt-0";

/**
 * Chapter 01. The alert exactly as REAL-INC-003 recorded it -- the actor,
 * the reported symptoms, and, just as importantly, the fields the alert did
 * not carry. An incident does not arrive as a diagnosis; it arrives as a
 * partial description of something going wrong, and the homepage says so
 * with the artifact rather than about it.
 */
export function DisturbanceSection() {
  const { replayQuery } = useShowcaseIncident(INCIDENT_ID);

  if (replayQuery.isLoading) {
    return <LoadingState label={`Loading ${INCIDENT_ID}`} />;
  }
  if (replayQuery.isError || !replayQuery.data) {
    return <ErrorState description={`${INCIDENT_ID}'s showcase replay could not be loaded right now.`} />;
  }

  const alert = replayQuery.data.timeline_events.find((event) => event.event_id === ALERT_EVENT_ID);
  if (!alert) {
    return (
      <ErrorState
        description={`The ${ALERT_EVENT_ID} alert event was not found in the bundled ${INCIDENT_ID} transcript.`}
      />
    );
  }

  const symptoms = (alert.detail ?? "")
    .replace(/^Symptoms reported:\s*/i, "")
    .split(",")
    .map((symptom) => symptom.trim())
    .filter(Boolean);

  return (
    <div className="grid gap-px overflow-hidden border border-rule-standard bg-rule-quiet sm:grid-cols-2">
      <div className="bg-surface-field p-6 sm:p-8">
        <MetaLabel>Reported</MetaLabel>
        <p className="mt-3 text-lg font-medium text-text-primary">{alert.title}</p>
        <ul className="mt-5 flex flex-col gap-2">
          {symptoms.map((symptom) => (
            <li key={symptom} className="flex gap-3">
              <span aria-hidden="true" className="mt-2 size-1.5 shrink-0 bg-semantic-failed" />
              <Caption className="text-text-secondary">{symptom}</Caption>
            </li>
          ))}
        </ul>
        <p className="mt-6 font-mono text-annotation text-text-muted">
          actor · {alert.actor ?? "unknown"} · {alert.event_id}
        </p>
      </div>

      <div className="bg-surface-annotation p-6 sm:p-8">
        <MetaLabel>Not yet known</MetaLabel>
        <ul className="mt-3 flex flex-col gap-3">
          {[
            "Which component actually failed",
            "By what mechanism it failed",
            "Which dependency carried the failure",
            "Whether any remediation is warranted",
          ].map((unknown) => (
            <li key={unknown} className="flex gap-3">
              <span aria-hidden="true" className="mt-2 h-px w-3 shrink-0 bg-semantic-unavailable" />
              <Caption>{unknown}</Caption>
            </li>
          ))}
        </ul>
        <Caption className="mt-6 italic">
          ARGUS starts here, with the same partial description an on-call engineer gets.
        </Caption>
      </div>
    </div>
  );
}
