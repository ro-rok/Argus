/**
 * M10.2 Phase B: the ONE canonical frontend presentation projection of
 * backend investigation truth. This is not a second source of truth --
 * every field here is either directly copied from a backend-confirmed
 * value or explicitly marked unavailable with a reason. No component may
 * invent a field not represented here; no reducer may populate a field
 * with a guessed/inferred value.
 *
 * Two independent, backend-confirmed sources feed this same shape (see
 * `event-reducer.ts` and `showcase-reducer.ts`):
 *   - "live": `ARGUS_INVESTIGATION_EVENT_V1` (durable per-incident event
 *     log, read via the SSE endpoint) + the current `IncidentRecordDTO`
 *     snapshot for a real, backend-tracked investigation.
 *   - "showcase_replay": `ARGUS_INVESTIGATION_REPLAY_V1` (a static,
 *     hash-verified demo transcript for one of the five REAL-INC-* chaos
 *     incidents), which predates the M10.0 event log and has no
 *     per-node event history at all -- only a curated timeline.
 *
 * `Maybe<T>` is the one honesty mechanism: a field is either genuinely
 * `available` with real data, or `unavailable` with a specific reason.
 * There is no third option and no default value.
 */

export type Unavailable = { available: false; reason: string };
export type Available<T> = { available: true; value: T };
export type Maybe<T> = Available<T> | Unavailable;

export function available<T>(value: T): Available<T> {
  return { available: true, value };
}

export function unavailable(reason: string): Unavailable {
  return { available: false, reason };
}

/**
 * The milestone's required minimum vocabulary is idle/starting/running/
 * completed/failed/cancelled/unknown. `escalated` is added on top because
 * it is a real, distinct, backend-confirmed terminal status
 * (`IncidentRecord.status` can literally be `"escalated"`, per
 * `InvestigationService._terminal_status()`) -- collapsing it into
 * "completed" or "failed" would be less honest than representing it
 * separately. `cancelled` has no backend-supported meaning anywhere in
 * this codebase today (no cancellation endpoint/status exists) and is kept
 * only because the spec requires the state to exist in the vocabulary;
 * the reducers below never produce it.
 */
export type LifecycleStatus =
  | "idle"
  | "starting"
  | "running"
  | "completed"
  | "escalated"
  | "failed"
  | "cancelled"
  | "unknown";

export type NodeStatus = "pending" | "running" | "completed" | "failed" | "skipped";

export interface NodePresentation {
  name: string;
  status: NodeStatus;
  /** How many times this node has started (the evidence-gathering loop can
   * run 1-3 times) -- not a boolean "ran" flag, since a re-run node is
   * genuinely different information from a first run. */
  startCount: number;
  lastStartedAt: string | null;
  lastCompletedAt: string | null;
  /** The bounded `node.completed` summary payload, verbatim -- never the
   * raw graph state. Engineering-mode-only display. */
  lastSummary: Record<string, unknown> | null;
  failureReason: string | null;
  skipReasonCode: string | null;
}

export interface EvidencePresentation {
  evidenceId: string;
  /** "tool_observation" | "retrieved_context" -- matches
   * `components/evidence/evidence-card.tsx`'s `kind` prop exactly so the
   * Theater can hand this straight to the existing M10.1 primitive. */
  kind: "tool_observation" | "retrieved_context";
  sourceName: string;
  status: string;
  summary: string | null;
  detail: string | null;
  toolArgs: Record<string, unknown> | null;
  occurredAt: string | null;
  timestampRelativeMs: number | null;
  provenanceClass: string | null;
}

export interface TimelineEntryPresentation {
  id: string;
  sequence: number;
  title: string;
  summary: string;
  status: string;
  actor: string;
  /** The originating event_type ("node.completed", "tool.call.failed", ...)
   * for live sources, or the replay `phase` for showcase sources -- kept as
   * a free string since the two vocabularies are genuinely different, not
   * unified into a fabricated shared enum. */
  phaseOrEventType: string;
  provenanceClass: string;
  occurredAt: string | null;
  timestampRelativeMs: number | null;
  nodeName: string | null;
  evidenceIds: string[];
  historicalUnavailableReason: string | null;
  /** Engineering-mode-only: the raw envelope/event, verbatim. */
  raw: unknown;
}

export interface ApprovalPresentation {
  required: boolean;
  resolved: boolean;
  decision: string | null;
  reason: string | null;
  hypothesisExcerpt: string | null;
  proposedAction: Record<string, unknown> | null;
  recoveryCriteria: Record<string, unknown> | null;
}

export interface ConfidencePresentation {
  value: number;
  components: Record<string, unknown> | null;
}

export interface HypothesisPresentation {
  excerpt: string;
  structuredCausalStatus: string | null;
  structuredCausalStatusV3: string | null;
}

export interface IncidentPresentationCapabilities {
  /** Can this projection ever receive further updates (live tail)? */
  liveUpdatesSupported: boolean;
  /** Can the timeline be scrubbed/played back locally? Always true once any
   * events/timeline entries exist. */
  replaySupported: boolean;
  /** Can a human approval decision be submitted through the canonical API
   * layer and actually change backend state? False for showcase replay --
   * the decision already happened, historically, and is read-only. */
  approvalMutationSupported: boolean;
  /** Is there per-node engineering detail (raw payloads, event ids, tool
   * names, timestamps) beyond the story-mode narrative? */
  engineeringDetailAvailable: boolean;
}

export interface IncidentPresentationProjection {
  source: "live" | "showcase_replay";
  incidentId: string;
  title: string;
  subtitle: Maybe<string>;
  narrativeSummary: Maybe<string>;
  lifecycleStatus: LifecycleStatus;
  currentNodeName: string | null;
  nodes: Maybe<NodePresentation[]>;
  evidence: EvidencePresentation[];
  timeline: TimelineEntryPresentation[];
  hypothesis: Maybe<HypothesisPresentation>;
  confidence: Maybe<ConfidencePresentation>;
  approval: Maybe<ApprovalPresentation>;
  actionProposal: Maybe<Record<string, unknown>>;
  recovery: Maybe<Record<string, unknown>>;
  finalState: Maybe<Record<string, unknown>>;
  capabilities: IncidentPresentationCapabilities;
}
