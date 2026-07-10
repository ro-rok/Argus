/**
 * M10.2 Phase G (showcase track): deterministic, pure projection from the
 * static, hash-verified `ARGUS_INVESTIGATION_REPLAY_V1` transcript (the
 * five REAL-INC-* demo incidents) onto the SAME canonical
 * `IncidentPresentationProjection` the live event reducer produces (see
 * `event-reducer.ts`). This is a genuinely different backend truth --
 * these incidents predate the M10.0 per-node event contract and have no
 * `investigation_events` history at all -- so it is a separate reducer,
 * not a reinterpretation of the live one.
 *
 * Per-node graph status is deliberately left `unavailable` here rather
 * than inferred from `ReplayEvent.phase`/`source_node`: the replay
 * contract's own phase vocabulary does not map 1:1 onto the 14-node graph
 * (e.g. "tool_result" could belong to any `gather_evidence` round), and
 * guessing a fixed node-by-node status list from a curated narrative
 * timeline would be exactly the kind of "synthesize historical
 * transitions" this milestone forbids.
 */

import type {
  EvaluationSummary,
  ForensicSummary,
  ReplayEvent,
  ReplayTranscript,
  ShowcaseEvidenceAppendix,
} from "./replay-types";
import {
  available,
  unavailable,
  type ApprovalPresentation,
  type ConfidencePresentation,
  type EvidencePresentation,
  type HypothesisPresentation,
  type IncidentPresentationProjection,
  type LifecycleStatus,
  type Maybe,
  type TimelineEntryPresentation,
} from "./projection-types";

function deriveLifecycleStatus(transcript: ReplayTranscript): LifecycleStatus {
  const status = transcript.final_state?.final_status ?? transcript.final_state?.argus_incident_final_status;
  if (status === "completed") return "completed";
  if (status === "escalated") return "escalated";
  if (status === "failed") return "failed";
  return "unknown";
}

function evidenceKindFor(replayKind: string | undefined): "tool_observation" | "retrieved_context" {
  return replayKind === "retrieved_context" ? "retrieved_context" : "tool_observation";
}

function buildEvidenceFromAppendix(appendix: ShowcaseEvidenceAppendix): EvidencePresentation[] {
  return appendix.entries.map((entry) => ({
    evidenceId: entry.evidence_id,
    kind: evidenceKindFor(entry.kind === "retrieved_context" ? "retrieved_context" : "tool_observation"),
    sourceName: entry.tool_name ?? "retrieved context",
    status: entry.provenance_class === "forensic_inference" ? "not_assessable" : "observed",
    summary: entry.summary,
    detail: entry.detail,
    toolArgs: entry.tool_args_scrubbed,
    occurredAt: null,
    timestampRelativeMs: null,
    provenanceClass: entry.provenance_class,
  }));
}

function buildEvidenceFromTimeline(events: ReplayEvent[]): EvidencePresentation[] {
  const seen = new Map<string, EvidencePresentation>();
  for (const event of events) {
    for (const evidenceId of event.evidence_ids) {
      if (seen.has(evidenceId)) continue;
      seen.set(evidenceId, {
        evidenceId,
        kind: evidenceKindFor(event.tool_name ? "tool_observation" : "retrieved_context"),
        sourceName: event.tool_name ?? event.source_node ?? "unknown",
        status: event.provenance_class === "forensic_inference" ? "not_assessable" : "observed",
        summary: event.tool_result_summary ?? event.summary,
        detail: event.detail,
        toolArgs: event.tool_args_scrubbed,
        occurredAt: null,
        timestampRelativeMs: event.timestamp_relative_ms,
        provenanceClass: event.provenance_class,
      });
    }
  }
  return Array.from(seen.values());
}

function buildTimeline(events: ReplayEvent[]): TimelineEntryPresentation[] {
  return events.map((event) => ({
    id: event.event_id,
    sequence: event.sequence_index,
    title: event.title,
    summary: event.summary,
    status: event.status,
    actor: event.actor,
    phaseOrEventType: event.phase,
    provenanceClass: event.provenance_class,
    occurredAt: null,
    timestampRelativeMs: event.timestamp_relative_ms,
    nodeName: event.source_node,
    evidenceIds: event.evidence_ids,
    historicalUnavailableReason: event.historical_unavailable_reason,
    raw: event,
  }));
}

function deriveHypothesis(events: ReplayEvent[]): Maybe<HypothesisPresentation> {
  // `phase` groups every event about a topic, including an evaluator's
  // verdict on it -- only `presentation_role === "agent_said"` is actually
  // the agent's own hypothesis text (see `ReplayEvent`'s docstring); an
  // `evaluator_result` sharing the same phase must never be presented as
  // what the agent said.
  const isAgentSaid = (event: ReplayEvent) => event.presentation_role === "agent_said";
  const causal = [...events].reverse().find((event) => (event.phase === "causal_hypothesis_v3" || event.phase === "causal_hypothesis_v2") && isAgentSaid(event));
  const freeText = [...events].reverse().find((event) => event.phase === "hypothesis" && isAgentSaid(event));
  const source = causal ?? freeText;
  if (!source) return unavailable("No hypothesis phase was reconstructed for this replay transcript.");
  return available({
    excerpt: source.summary,
    structuredCausalStatus: causal?.grounding_status ?? null,
    structuredCausalStatusV3: causal?.phase === "causal_hypothesis_v3" ? (causal.grounding_status ?? null) : null,
  });
}

function deriveConfidence(events: ReplayEvent[]): Maybe<ConfidencePresentation> {
  const withSnapshot = [...events].reverse().find((event) => event.confidence_snapshot);
  if (!withSnapshot?.confidence_snapshot) {
    return unavailable("This replay transcript did not capture a numeric confidence score for any assertion.");
  }
  const value = withSnapshot.confidence_snapshot.value;
  if (typeof value !== "number") {
    return unavailable("This replay transcript did not capture a numeric confidence score for any assertion.");
  }
  return available({ value, components: withSnapshot.confidence_snapshot });
}

function deriveApproval(events: ReplayEvent[]): Maybe<ApprovalPresentation> {
  const approvalEvent = [...events].reverse().find((event) => event.phase === "approval_or_escalation");
  if (!approvalEvent) return unavailable("This replay transcript has no approval-or-escalation phase.");
  return available({
    required: true,
    resolved: true,
    decision: approvalEvent.status,
    reason: approvalEvent.detail,
    hypothesisExcerpt: null,
    proposedAction: null,
    recoveryCriteria: null,
  });
}

function deriveActionProposal(events: ReplayEvent[]): Maybe<Record<string, unknown>> {
  const event = [...events].reverse().find((entry) => entry.phase === "action_decision");
  if (!event) return unavailable("This replay transcript has no action-decision phase.");
  return available({ summary: event.summary, detail: event.detail, status: event.status });
}

function deriveRecovery(events: ReplayEvent[]): Maybe<Record<string, unknown>> {
  const event = [...events].reverse().find((entry) => entry.phase === "recovery");
  if (!event) return unavailable("This replay transcript has no recovery phase.");
  return available({ summary: event.summary, detail: event.detail, status: event.status });
}

function deriveFinalState(
  transcript: ReplayTranscript,
  evaluationSummary: EvaluationSummary,
  forensicSummary: ForensicSummary,
): Maybe<Record<string, unknown>> {
  return available({
    finalState: transcript.final_state,
    evaluationSummary,
    forensicSummary,
    knownLimitations: transcript.known_limitations,
    historicalLimitations: transcript.historical_limitations,
  });
}

export interface ProjectFromReplayOptions {
  evidenceAppendix?: ShowcaseEvidenceAppendix;
}

export function projectFromReplayTranscript(
  transcript: ReplayTranscript,
  options: ProjectFromReplayOptions = {},
): IncidentPresentationProjection {
  const events = [...transcript.timeline_events].sort((a, b) => a.sequence_index - b.sequence_index);
  const lastWithNode = [...events].reverse().find((event) => event.source_node);

  return {
    source: "showcase_replay",
    incidentId: transcript.incident_id,
    title: transcript.title,
    subtitle: available(transcript.subtitle),
    narrativeSummary: available(transcript.narrative_summary),
    lifecycleStatus: deriveLifecycleStatus(transcript),
    currentNodeName: lastWithNode?.source_node ?? null,
    nodes: unavailable(
      "Showcase replay transcripts predate the M10.0 per-node event contract; only a curated timeline is available, not a full per-node execution graph.",
    ),
    evidence: options.evidenceAppendix ? buildEvidenceFromAppendix(options.evidenceAppendix) : buildEvidenceFromTimeline(events),
    timeline: buildTimeline(events),
    hypothesis: deriveHypothesis(events),
    confidence: deriveConfidence(events),
    approval: deriveApproval(events),
    actionProposal: deriveActionProposal(events),
    recovery: deriveRecovery(events),
    finalState: deriveFinalState(transcript, transcript.evaluation_summary, transcript.forensic_summary),
    capabilities: {
      liveUpdatesSupported: false,
      replaySupported: true,
      approvalMutationSupported: false,
      engineeringDetailAvailable: true,
    },
  };
}

/** Theater scrub-cursor support -- see `event-reducer.ts`'s
 * `projectLiveWindow()` for the identical rationale. `cursorIndex === null`
 * means "the full transcript" (showcase transcripts have no separate
 * "live tip" concept -- they are always complete). */
export function projectShowcaseWindow(
  transcript: ReplayTranscript,
  cursorIndex: number | null,
  options: ProjectFromReplayOptions = {},
): IncidentPresentationProjection {
  const sorted = [...transcript.timeline_events].sort((a, b) => a.sequence_index - b.sequence_index);
  const windowed = cursorIndex === null ? sorted : sorted.slice(0, cursorIndex + 1);
  return projectFromReplayTranscript({ ...transcript, timeline_events: windowed }, options);
}
