/**
 * Phase 4: the Human Authority and Recovery chapters' facts.
 *
 * Both chapters exist because the accepted artifacts already make the
 * distinction the homepage needs to teach:
 *
 *  - `approval_or_escalation` is the boundary. Across the accepted corpus it
 *    resolves two different ways -- `approved` (REAL-INC-001/002/004) and
 *    `escalated`, meaning no approval was even requested and the incident
 *    left the system (REAL-INC-003/005). Both are real terminal states of
 *    the same gate.
 *  - `recovery` is a *separate* event, produced by a different actor (the
 *    chaos controller, not the agent), carrying its own
 *    `fault_restoration_attempted` / `fault_restoration_succeeded` and
 *    pre/post-restoration preflight result. REAL-INC-003's own recovery
 *    summary states it is "independent of the agent's escalation outcome".
 *
 * Nothing here infers, merges or relabels: every field is read from the
 * bundled replay transcripts, and a missing event fails closed to
 * `unavailable` rather than producing a reassuring placeholder.
 */

import type { ReplayEvent, ReplayTranscript } from "@/lib/investigation/replay-types";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";

export interface AuthorityOutcome {
  incidentId: string;
  /** The event's own `status`, e.g. "approved" / "escalated". */
  status: string;
  title: string;
  /** The event's verbatim `summary` -- the machine-readable decision line. */
  summary: string;
  /** The event's `detail`, when the artifact carries one. */
  detail: string | null;
  actor: string | null;
  eventId: string;
}

export interface RecoveryRecord {
  incidentId: string;
  status: string;
  title: string;
  summary: string;
  actor: string | null;
  eventId: string;
  /** Sequence distance between the approval boundary and the recovery
   * record in the same transcript. Proves they are separate events, not one
   * combined "resolved" state. */
  eventsAfterBoundary: number | null;
}

export interface AuthorityAndRecovery {
  outcomes: AuthorityOutcome[];
  recoveries: RecoveryRecord[];
  /** Distinct `actor` values on the recovery events. When this does not
   * include the investigating agent, recovery demonstrably was not
   * self-reported. */
  recoveryActors: string[];
}

function findPhase(replay: ReplayTranscript, phase: string): ReplayEvent | undefined {
  return replay.timeline_events.find((event) => event.phase === phase);
}

/**
 * Reads the approval boundary and the recovery record out of each supplied
 * transcript. Every transcript must contribute both events; a transcript
 * missing either one fails the whole build closed, because a partially
 * populated boundary/recovery contrast would misrepresent the corpus.
 */
export function buildAuthorityAndRecovery(replays: ReplayTranscript[]): Maybe<AuthorityAndRecovery> {
  if (replays.length === 0) {
    return unavailable("No accepted replay transcripts were supplied for the authority and recovery chapters.");
  }

  const outcomes: AuthorityOutcome[] = [];
  const recoveries: RecoveryRecord[] = [];

  for (const replay of replays) {
    const boundary = findPhase(replay, "approval_or_escalation");
    if (!boundary || !boundary.status || !boundary.summary) {
      return unavailable(
        `${replay.incident_id} has no approval_or_escalation event in its bundled replay transcript; refusing to describe an approval boundary that the artifact does not record.`,
      );
    }

    const recovery = findPhase(replay, "recovery");
    if (!recovery || !recovery.status || !recovery.summary) {
      return unavailable(
        `${replay.incident_id} has no recovery event in its bundled replay transcript; refusing to present recovery as verified without the record that verifies it.`,
      );
    }

    if (recovery.sequence_index <= boundary.sequence_index) {
      return unavailable(
        `${replay.incident_id}'s recovery event does not follow its approval boundary; refusing to present a chronology the artifact contradicts.`,
      );
    }

    outcomes.push({
      incidentId: replay.incident_id,
      status: boundary.status,
      title: boundary.title,
      summary: boundary.summary,
      detail: boundary.detail ?? null,
      actor: boundary.actor ?? null,
      eventId: boundary.event_id,
    });

    recoveries.push({
      incidentId: replay.incident_id,
      status: recovery.status,
      title: recovery.title,
      summary: recovery.summary,
      actor: recovery.actor ?? null,
      eventId: recovery.event_id,
      eventsAfterBoundary: recovery.sequence_index - boundary.sequence_index,
    });
  }

  const recoveryActors = Array.from(
    new Set(recoveries.map((record) => record.actor).filter((actor): actor is string => Boolean(actor))),
  );

  return available({ outcomes, recoveries, recoveryActors });
}

/** Human-readable labels for the two real boundary outcomes. Any other
 * status falls through to the artifact's own wording rather than being
 * forced into this vocabulary. */
export const AUTHORITY_STATUS_LABELS: Record<string, string> = {
  approved: "Approved by a human",
  escalated: "Escalated to a human",
};

export function authorityStatusLabel(status: string): string {
  return AUTHORITY_STATUS_LABELS[status] ?? status;
}
