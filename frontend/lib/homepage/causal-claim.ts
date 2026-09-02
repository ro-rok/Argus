/**
 * Phase 4: the chapter-04 structured causal claim.
 *
 * Reads REAL-INC-003's accepted Causal Hypothesis V3 event and exposes its
 * five real causal fields with the evidence IDs each one actually cites.
 * This is the homepage's answer to "what explanation fits the evidence?" --
 * and, deliberately, the last chapter before the homepage shows that citing
 * evidence is not the same as being supported by it.
 *
 * Nothing is inferred. The field names, values and evidence IDs are read
 * verbatim; a transcript without the event, or without causal fields, fails
 * closed rather than presenting a partial hypothesis as a complete one.
 */

import type { ReplayTranscript } from "@/lib/investigation/replay-types";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";

/** The five ARGUS_STRUCTURED_CAUSAL_V3 dimensions, in the order the
 * narrative reads them: what broke visibly, what actually broke, how, along
 * which dependency, and what the consequence was. */
export const CAUSAL_FIELD_ORDER = [
  "symptom_component",
  "root_cause_component",
  "failure_mechanism",
  "dependency_or_resource",
  "causal_consequence",
] as const;

export type CausalFieldName = (typeof CAUSAL_FIELD_ORDER)[number];

export const CAUSAL_FIELD_LABELS: Record<CausalFieldName, string> = {
  symptom_component: "Symptom component",
  root_cause_component: "Root cause component",
  failure_mechanism: "Failure mechanism",
  dependency_or_resource: "Dependency or resource",
  causal_consequence: "Causal consequence",
};

export interface CausalClaimField {
  name: CausalFieldName;
  label: string;
  value: string;
  evidenceIds: string[];
  /** The artifact's own numeric uncertainty, when the run recorded one. */
  uncertainty: number | null;
}

export interface CausalClaim {
  incidentId: string;
  eventId: string;
  title: string;
  /** The event's verbatim `grounding_status` -- structural grounding only. */
  groundingStatusRaw: string | null;
  fields: CausalClaimField[];
}

const HYPOTHESIS_EVENT_ID = "evt-23";

export function buildCausalClaim(replay: ReplayTranscript): Maybe<CausalClaim> {
  const event = replay.timeline_events.find((entry) => entry.event_id === HYPOTHESIS_EVENT_ID);
  if (!event || !event.causal_fields) {
    return unavailable(
      `${replay.incident_id}'s Causal Hypothesis V3 event (${HYPOTHESIS_EVENT_ID}) carries no causal fields in the bundled replay transcript.`,
    );
  }

  const fields: CausalClaimField[] = [];
  for (const name of CAUSAL_FIELD_ORDER) {
    const field = event.causal_fields[name];
    if (!field || typeof field.value !== "string") {
      return unavailable(
        `${replay.incident_id}'s Causal Hypothesis V3 is missing the ${name} dimension; refusing to present an incomplete hypothesis as the full structured claim.`,
      );
    }
    fields.push({
      name,
      label: CAUSAL_FIELD_LABELS[name],
      value: field.value,
      evidenceIds: field.evidence_ids ?? [],
      uncertainty: field.uncertainty ?? null,
    });
  }

  return available({
    incidentId: replay.incident_id,
    eventId: event.event_id,
    title: event.title,
    groundingStatusRaw: event.grounding_status ?? null,
    fields,
  });
}

/** The evidence-source nodes the observation chapter presents, taken from
 * the architecture teaser's already-accepted real/simulated classification
 * rather than a second, drifting list. */
export const OBSERVATION_SOURCE_IDS = ["prometheus", "logs", "deploys", "rag"] as const;
