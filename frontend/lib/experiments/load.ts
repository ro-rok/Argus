/**
 * Reads the published bundles with same-origin requests only: exploring a
 * recorded experiment never touches a backend or a model.
 *
 * `ground_truth.json` is fetched only when the viewer asks to reveal it.
 */
import type {
  Alert, Audit, Diagnosis, Experiment, ExperimentEvent, GroundTruth, JudgeRequestDocument,
  LibraryEntry, LogRecord, Manifest, Metrics, RetrievedEvidence, SemanticJudgment, TimelineStep, ToolEvidence, Usage,
} from "./types";

const SAFE_ID = /^[a-z0-9][a-z0-9-]{2,120}$/;

function base(experimentId: string): string {
  if (!SAFE_ID.test(experimentId)) throw new Error("Unknown experiment.");
  return `/experiments/${experimentId}`;
}

async function fetchText(path: string): Promise<string> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(response.status === 404 ? "Not found." : `Request failed (${response.status}).`);
  return response.text();
}

const fetchJson = async <T,>(path: string): Promise<T> => JSON.parse(await fetchText(path)) as T;

export const parseLines = (text: string): LogRecord[] =>
  text.split("\n").filter(Boolean).map((line) => JSON.parse(line) as LogRecord);

export async function loadLibrary(): Promise<LibraryEntry[]> {
  return (await fetchJson<{ experiments: LibraryEntry[] }>("/experiments/index.json")).experiments;
}

export async function loadExperiment(id: string): Promise<Experiment> {
  const root = base(id);
  const [manifest, alert, metrics, logs, events] = await Promise.all([
    fetchJson<Manifest>(`${root}/manifest.json`),
    fetchJson<Alert>(`${root}/alert.json`),
    fetchJson<Metrics>(`${root}/metrics.json`),
    fetchText(`${root}/logs.jsonl`),
    fetchJson<{ events: ExperimentEvent[] }>(`${root}/events.json`),
  ]);
  return {
    manifest,
    alert,
    metrics: metrics.timestamps.length ? metrics : null,
    logs: parseLines(logs),
    events: events.events,
  };
}

export const loadGroundTruth = (id: string) => fetchJson<GroundTruth>(`${base(id)}/ground_truth.json`);

interface TraceEvent {
  event_type: string;
  node_name?: string | null;
  occurred_at: string;
  payload?: Record<string, unknown>;
}

interface ReplayEntry {
  title?: string | null;
  summary?: string | null;
  actor?: string;
  timestamp_relative_ms?: number | null;
}

interface Trace {
  events?: TraceEvent[];
  replay_timeline?: ReplayEntry[];
  usage?: Usage;
  duration_seconds?: number;
}

export function timelineFrom(trace: Trace): TimelineStep[] {
  if (trace.events) {
    const first = trace.events.length ? Date.parse(trace.events[0].occurred_at) : 0;
    return trace.events
      .filter((e) => e.event_type !== "node.started")
      .map((e) => ({
        label: [e.node_name, e.event_type].filter(Boolean).join(" · "),
        detail: String(e.payload?.safe_summary ?? e.payload?.tool_name ?? "") || null,
        offsetSeconds: (Date.parse(e.occurred_at) - first) / 1000,
      }));
  }
  return (trace.replay_timeline ?? []).map((entry) => ({
    label: entry.title ?? entry.actor ?? "step",
    detail: entry.summary ?? null,
    offsetSeconds: entry.timestamp_relative_ms == null ? null : entry.timestamp_relative_ms / 1000,
  }));
}

export async function loadDiagnosis(
  experimentId: string,
  id: string,
  has: { semantic: boolean; judgeRequest: boolean },
): Promise<Diagnosis> {
  if (!SAFE_ID.test(id)) throw new Error("Unknown diagnosis.");
  const root = `${base(experimentId)}/diagnoses/${id}`;
  const [audit, evidence, trace, evaluation, semantic, judgeRequest] = await Promise.all([
    fetchJson<Audit>(`${root}/audit.json`),
    fetchJson<{ tool_evidence: ToolEvidence[]; retrieved: RetrievedEvidence[] }>(`${root}/evidence.json`),
    fetchJson<Trace>(`${root}/trace.json`),
    fetchJson<Record<string, unknown>>(`${root}/evaluation.json`),
    has.semantic ? fetchJson<SemanticJudgment>(`${root}/semantic.json`) : null,
    has.judgeRequest ? fetchJson<JudgeRequestDocument>(`${root}/judge_request.json`) : null,
  ]);
  return {
    id,
    audit,
    toolEvidence: evidence.tool_evidence,
    retrieved: evidence.retrieved,
    timeline: timelineFrom(trace),
    usage: trace.usage ?? null,
    durationSeconds: trace.duration_seconds ?? null,
    semantic,
    judgeRequest,
    evaluation,
  };
}
