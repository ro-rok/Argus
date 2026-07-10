/**
 * M10.3: the homepage hero's compressed REAL-INC-003 micro-investigation.
 * `HERO_REPLAY_STEP_SELECTION` names real event IDs from the bundled
 * REAL-INC-003 replay transcript, in their existing causal order -- it never
 * introduces a new event, reorders one, or invents a transition. The only
 * homepage-authored value here is `presentationDelayMs`, pure UI choreography
 * (how long to hold each frame on screen), kept structurally separate from
 * any historical timestamp/latency field so it can never be mistaken for
 * one.
 */

import type { ReplayEvent, ReplayTranscript } from "@/lib/investigation/replay-types";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";

export interface HeroPresentationStep {
  replayEventId: string;
  presentationDelayMs: number;
  stageLabel: string;
}

/** Selected from the real 30-event REAL-INC-003 transcript:
 * evt-0 alert_received -> evt-2 context_retrieved (highest-scored retrieval)
 * -> evt-6 tool_result (first evidence gathered) -> evt-22
 * causal_hypothesis_v2 (hypothesis forms) -> evt-23 causal_hypothesis_v3
 * (full pass -- evidence validated) -> evt-26 approval_or_escalation
 * (decision reached). Strictly increasing sequence_index; verified again at
 * runtime in `buildHeroFrames` below. */
export const HERO_REPLAY_STEP_SELECTION: HeroPresentationStep[] = [
  { replayEventId: "evt-0", presentationDelayMs: 0, stageLabel: "Alert received" },
  { replayEventId: "evt-2", presentationDelayMs: 1400, stageLabel: "Context retrieved" },
  { replayEventId: "evt-6", presentationDelayMs: 1400, stageLabel: "Evidence gathered" },
  { replayEventId: "evt-22", presentationDelayMs: 1800, stageLabel: "Hypothesis formed" },
  { replayEventId: "evt-23", presentationDelayMs: 1800, stageLabel: "Evidence validated" },
  { replayEventId: "evt-26", presentationDelayMs: 1600, stageLabel: "Decision reached" },
];

export interface HeroFrame {
  stageLabel: string;
  presentationDelayMs: number;
  event: ReplayEvent;
}

/**
 * Pure: looks up each selected step by real `event_id` in the given
 * transcript. Returns `unavailable` (never a fabricated placeholder frame)
 * if a selected event is missing, or if the selection somehow isn't in
 * strictly increasing causal order -- both defensive checks against silent
 * upstream drift, not something expected to trigger against the frozen
 * accepted artifact.
 */
export function buildHeroFrames(replay: ReplayTranscript): Maybe<HeroFrame[]> {
  const byId = new Map(replay.timeline_events.map((event) => [event.event_id, event]));
  const frames: HeroFrame[] = [];

  for (const step of HERO_REPLAY_STEP_SELECTION) {
    const event = byId.get(step.replayEventId);
    if (!event) {
      return unavailable(`Hero replay event "${step.replayEventId}" was not found in the bundled ${replay.incident_id} transcript.`);
    }
    frames.push({ stageLabel: step.stageLabel, presentationDelayMs: step.presentationDelayMs, event });
  }

  for (let i = 1; i < frames.length; i += 1) {
    if (frames[i].event.sequence_index <= frames[i - 1].event.sequence_index) {
      return unavailable("Hero replay event selection is not in strictly increasing causal order.");
    }
  }

  return available(frames);
}

export const HERO_TOTAL_PRESENTATION_MS = HERO_REPLAY_STEP_SELECTION.reduce(
  (total, step) => total + step.presentationDelayMs,
  0,
);
