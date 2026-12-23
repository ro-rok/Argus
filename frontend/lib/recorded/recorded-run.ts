/**
 * One deterministic reading of a recorded incident for the homepage: its
 * steps in recorded order, what ARGUS answered, the record each answer cites,
 * and how that citation fared when it was checked. Pure and serializable, so
 * the server builds it once and the client only draws it.
 *
 * Three verdicts stay separate throughout: whether a citation exists, whether
 * a later check found that it supports the answer, and whether the evaluator
 * scored the answer correct. An unchecked citation is never shown as holding.
 */

import type {
  ReplayEvent,
  ReplayPhase,
  ReplayTranscript,
  ShowcaseEvidenceAppendix,
  ShowcaseEvidenceEntry,
  ShowcaseIncidentSummary,
} from "@/lib/investigation/replay-types";
import { ACCOUNTS, type RecordedIncidentId } from "./accounts";

export type MarkKind =
  | "supported"
  | "recovered"
  | "failed"
  | "gap"
  | "policy"
  | "human"
  | "observation"
  | "context"
  | "unavailable"
  | "neutral"
  | "evaluator"
  | "inference";

export interface Mark {
  kind: MarkKind;
  label: string;
}

export type ChapterKey = "detection" | "context" | "evidence" | "explanation" | "decision" | "outcome";

export const CHAPTERS: { key: ChapterKey; label: string; phases: ReplayPhase[] }[] = [
  { key: "detection", label: "Detection", phases: ["alert_received"] },
  { key: "context", label: "Context", phases: ["triage", "context_retrieved", "investigation_planned"] },
  { key: "evidence", label: "Evidence", phases: ["tool_call", "tool_result", "evidence_gap", "tool_query_contract_rejected"] },
  { key: "explanation", label: "Explanation", phases: ["hypothesis", "causal_hypothesis_v2", "causal_hypothesis_v3", "evidence_validation", "confidence"] },
  { key: "decision", label: "Decision", phases: ["action_decision", "approval_or_escalation"] },
  { key: "outcome", label: "Outcome", phases: ["recovery", "postmortem"] },
];

/** How an answer and its record are drawn: joined, set apart, unchecked,
 * nothing there, or the answer itself left empty. */
export type PairKind = "held" | "apart" | "open" | "void" | "blank";

type RecordShape = "error" | "zero" | "data" | "context" | "missing";

export interface RunStep {
  index: number;
  chapter: ChapterKey;
  title: string;
  body: string;
  mark: Mark;
  time: string | null;
  tied: boolean;
  recordIds: string[];
  /** True when an answer cites a record this step produced. */
  cited: boolean;
  reason: string | null;
}

export interface RunRecord {
  id: string;
  short: string;
  source: string;
  title: string;
  reading: string;
  shape: RecordShape;
  mark: Mark;
  citedBy: string[];
  isContext: boolean;
}

export interface RunClaim {
  field: string;
  name: string;
  value: string | null;
  recordIds: string[];
  pair: PairKind;
  support: Mark;
  evaluator: Mark;
}

export interface RunChapter {
  key: ChapterKey;
  label: string;
  steps: number[];
}

export interface RecordedRun {
  id: string;
  headline: [string, string];
  line: string;
  weak: string[];
  decision: Mark & { key: "approved" | "escalated" | "other"; text: string; stepIndex: number };
  score: { correct: number; total: number };
  steps: RunStep[];
  chapters: RunChapter[];
  claims: RunClaim[];
  records: RunRecord[];
}

/** The part of a falsification report this projection reads. */
export interface SemanticAssertion {
  assertion_field: string;
  assertion_value: string | null;
  semantic_support_status: string;
}

export interface RunSources {
  summary: ShowcaseIncidentSummary;
  replay: ReplayTranscript;
  evidence: ShowcaseEvidenceAppendix;
  semantic?: { all_assertions?: readonly SemanticAssertion[] } | null;
}

const FIELD_NAMES: Record<string, string> = {
  root_cause_component: "Root cause",
  affected_component: "Affected component",
  failure_mechanism: "How it failed",
  symptom_component: "Where it hurt",
  dependency_or_resource: "Dependency",
  causal_consequence: "What users felt",
};
const FIELD_ORDER = Object.keys(FIELD_NAMES);

const TOOL_NAMES: Record<string, string> = {
  search_logs: "Log search",
  query_metrics: "Metric query",
  list_recent_deploys: "Deploy list",
};

const SHAPE_MARK: Record<RecordShape, Mark> = {
  error: { kind: "failed", label: "Returned an error" },
  zero: { kind: "gap", label: "Found nothing" },
  data: { kind: "observation", label: "Returned data" },
  context: { kind: "context", label: "Runbook text" },
  missing: { kind: "unavailable", label: "Not in the package" },
};

const clean = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();
const number = (value: unknown) => Number(value).toLocaleString("en-US", { maximumFractionDigits: 2 });
const capitalize = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

function parseObject(text: string | null): Record<string, unknown> | null {
  try {
    const value: unknown = JSON.parse(text ?? "");
    return value && typeof value === "object" ? (value as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

export function formatRecordedTime(ms: number | null): string | null {
  if (ms === null) return null;
  const seconds = Math.round(ms / 1000);
  return `T+${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

/** What a record actually came back with. Reads only the stored content. */
function readRecord(entry: ShowcaseEvidenceEntry): { shape: RecordShape; reading: string; title: string } {
  const detail = entry.detail ?? "";
  const args = entry.tool_args_scrubbed ?? {};
  if (entry.kind === "retrieved_context") {
    const [first, ...others] = detail.split("\n");
    const long = first.length > 90;
    return { shape: "context", title: long ? "Service map" : first, reading: clean(long ? detail : others.join(" ")) };
  }
  const title =
    entry.tool_name === "search_logs"
      ? args.query ? `Logs for “${args.query}”` : "Log search"
      : entry.tool_name === "query_metrics"
        ? args.metric ? `Metric “${args.metric}”` : "Metric query"
        : `Recent deploys${args.service ? ` of ${args.service}` : ""}`;
  const body = parseObject(entry.detail);
  if (body?.error) {
    const unsupported = /does not support/.test(String(body.error));
    return {
      shape: "error",
      title,
      reading: unsupported
        ? `The metrics provider does not support “${args.metric}”, so nothing was measured.`
        : "The query ran but the provider returned no data.",
    };
  }
  if (body && "match_count" in body) {
    if (body.match_count !== 0) return { shape: "data", title, reading: `${body.match_count} log lines matched “${body.query}”.` };
    const raw = (body.query_provenance as { raw_line_count?: number } | undefined)?.raw_line_count;
    return { shape: "zero", title, reading: `No log line matched “${body.query}”.${raw ? ` ${number(raw)} raw lines were in scope.` : ""}` };
  }
  if (body && "current" in body) {
    const metric = capitalize(String(body.metric).replace(/_/g, " "));
    const baseline = body.baseline == null ? "No baseline was recorded." : `The baseline was ${number(body.baseline)}.`;
    return { shape: "data", title, reading: `${metric} read ${number(body.current)} ${body.unit ?? ""} over ${body.window_minutes} minutes. ${baseline}` };
  }
  if (Array.isArray(body?.deploys)) {
    const deploys = body.deploys as { version: string; commit_message: string }[];
    return {
      shape: "data",
      title,
      reading: `${deploys.length === 1 ? "One deploy" : `${deploys.length} deploys`} listed: ${deploys.map((deploy) => `${deploy.version}, “${deploy.commit_message}”`).join("; ")}.`,
    };
  }
  if (/match_count=0/.test(detail)) return { shape: "zero", title, reading: `No log line matched${args.query ? ` “${args.query}”` : ""}.` };
  return { shape: "data", title, reading: clean(detail || entry.summary || "No content was recorded for this record.") };
}

function shortId(id: string): string {
  const observation = /(obs-\d+)$/.exec(id);
  if (observation) return observation[1];
  const chunk = /chunk-([0-9a-f]{4})/.exec(id);
  return chunk ? `runbook ${chunk[1]}` : (id.split(":").pop() ?? id);
}

function stepMark(event: ReplayEvent, shape: RecordShape | null): Mark {
  if (event.provenance_class === "historical_unavailable") return { kind: "unavailable", label: "Not recorded" };
  if (event.phase === "approval_or_escalation") {
    if (event.status === "approved") return { kind: "human", label: "Approved by an operator" };
    if (event.status === "escalated") return { kind: "policy", label: "Escalated by ARGUS" };
    return { kind: "unavailable", label: "Not recorded" };
  }
  if (event.phase === "alert_received") return { kind: "neutral", label: "Alert received" };
  if (event.phase === "recovery") return { kind: "recovered", label: "Recovered" };
  if (event.phase === "tool_result") {
    if (event.status === "failed") return SHAPE_MARK.error;
    return shape === "zero" ? SHAPE_MARK.zero : SHAPE_MARK.data;
  }
  if (event.phase === "evidence_gap") return { kind: "gap", label: "Evidence gap" };
  if (event.provenance_class === "evaluator_result") return { kind: "evaluator", label: "Scored after the run" };
  if (event.provenance_class === "forensic_inference") return { kind: "inference", label: "Reconstructed after the run" };
  if (event.phase === "context_retrieved") return { kind: "context", label: "Runbook recalled" };
  return { kind: "neutral", label: "Written by ARGUS" };
}

function stepText(event: ReplayEvent, entry: ShowcaseEvidenceEntry | undefined): { title: string; body: string } {
  const args = entry?.tool_args_scrubbed ?? {};
  const record = entry ? readRecord(entry) : null;
  switch (event.phase) {
    case "alert_received":
      return { title: "The alert arrives", body: clean(event.detail).replace(/^Symptoms reported: /, "Reported: ") };
    case "triage":
      return { title: "Triage ran", body: "Its output was not saved with this run." };
    case "investigation_planned":
      return { title: "A plan was made", body: "The plan text was not saved with this run." };
    case "postmortem":
      return { title: "A postmortem was written", body: "Its text was not saved with this run." };
    case "recovery":
      return { title: "The fault is removed", body: "The test harness restored the system and its checks passed. ARGUS did not do this." };
    case "approval_or_escalation":
      if (event.status === "approved") return { title: "An operator approves", body: "The approval covered simulated execution only. Nothing real was changed." };
      if (event.status === "escalated") return { title: "ARGUS escalates", body: "No approval was requested and no action ran." };
      break;
    case "action_decision":
      return event.provenance_class === "historical_unavailable"
        ? { title: "The proposed action", body: "It was not saved with this run." }
        : { title: "A repair is proposed", body: clean(event.summary) };
    case "context_retrieved":
      if (record) return { title: `Recalled “${record.title}”`, body: record.reading };
      break;
    case "tool_result":
      if (record && Object.keys(args).length > 0) {
        const where = args.service ? ` in ${args.service}` : "";
        const title =
          event.tool_name === "search_logs"
            ? `Searched logs for “${args.query}”`
            : event.tool_name === "query_metrics"
              ? `Asked for ${args.metric}${where}`
              : `Listed recent deploys${args.service ? ` of ${args.service}` : ""}`;
        return { title, body: record.reading };
      }
      return {
        title: clean(event.title).replace(/^(search_logs|query_metrics|list_recent_deploys): /, (_, tool: string) => `${TOOL_NAMES[tool]}: `),
        body: record?.reading ?? clean(event.summary),
      };
    case "causal_hypothesis_v2":
    case "causal_hypothesis_v3":
      if (event.provenance_class === "artifact_derived") {
        return event.phase === "causal_hypothesis_v3"
          ? { title: "ARGUS writes its explanation", body: "Five fields, each with the records it cites." }
          : { title: "A first structured answer", body: "Four fields, in the older format that does not separate symptom from cause." };
      }
      break;
  }
  if (event.provenance_class === "evaluator_result") return { title: "The evaluator scores it", body: "Scored after the run against the fault that was injected." };
  return { title: clean(event.title), body: clean(event.summary || event.detail) };
}

const LEGACY_SCORE: Record<string, string> = {
  affected_component: "affected_component_match",
  failure_mechanism: "failure_mechanism_match",
  dependency_or_resource: "dependency_match",
  causal_consequence: "causal_consequence_match",
};

const SUPPORT: Record<string, { pair: PairKind; support: Mark }> = {
  supported: { pair: "held", support: { kind: "supported", label: "Citation supports it" } },
  unsupported: { pair: "apart", support: { kind: "failed", label: "Citation does not support it" } },
  insufficient_evidence: { pair: "apart", support: { kind: "gap", label: "Citation is a failed query" } },
  contradicted: { pair: "apart", support: { kind: "failed", label: "Citation contradicts it" } },
};
const NOT_JUDGED = { pair: "open", support: { kind: "neutral", label: "Citation not judged" } } as const;

function readClaims(events: ReplayEvent[], sources: RunSources, known: Map<string, ShowcaseEvidenceEntry>): RunClaim[] {
  const answers = events.filter(
    (event) =>
      (event.phase === "causal_hypothesis_v2" || event.phase === "causal_hypothesis_v3") &&
      event.causal_fields &&
      event.provenance_class === "artifact_derived",
  );
  const answer = answers.at(-1);
  if (!answer?.causal_fields) return [];

  const evaluation = events.find((event) => event.provenance_class === "evaluator_result" && event.phase === answer.phase);
  const dimensions = sources.summary.dimension_matches;
  const isV3 = answer.phase === "causal_hypothesis_v3";
  const evaluated = evaluation?.causal_fields as Record<string, unknown> | null | undefined;
  const scores = (isV3 ? (evaluated?.v3_dimension_scores ?? dimensions) : (evaluated?.v2_dimension_scores ?? {})) as Record<string, unknown>;

  const claims = Object.entries(answer.causal_fields).map(([field, answered]): RunClaim => {
    const value = answered?.value == null ? null : String(answered.value);
    const recordIds = answered?.evidence_ids ?? [];
    const correct = scores[`${field}_correct`] ?? dimensions[LEGACY_SCORE[field]];
    const judged = sources.semantic?.all_assertions?.find(
      (assertion) => assertion.assertion_field === field && assertion.assertion_value === value,
    );

    let verdict: { pair: PairKind; support: Mark };
    if (value === null) verdict = { pair: "blank", support: { kind: "unavailable", label: "Left empty" } };
    else if (recordIds.length === 0) verdict = { pair: "void", support: { kind: "unavailable", label: "No citation recorded" } };
    else if (recordIds.every((id) => !known.has(id))) verdict = { pair: "void", support: { kind: "unavailable", label: "Cited record is missing" } };
    else verdict = (judged && SUPPORT[judged.semantic_support_status]) || NOT_JUDGED;

    return {
      field,
      name: FIELD_NAMES[field] ?? field.replace(/_/g, " "),
      value,
      recordIds,
      ...verdict,
      evaluator:
        correct === true
          ? { kind: "supported", label: "Scored correct" }
          : correct === false
            ? { kind: "failed", label: "Scored incorrect" }
            : { kind: "unavailable", label: "Not scored" },
    };
  });
  const order = (field: string) => (FIELD_ORDER.includes(field) ? FIELD_ORDER.indexOf(field) : FIELD_ORDER.length);
  return claims.sort((a, b) => order(a.field) - order(b.field));
}

export function buildRecordedRun(sources: RunSources): RecordedRun {
  const { summary, replay, evidence } = sources;
  // Recorded order is `sequence_index`. A shared or missing timestamp never
  // reorders two steps.
  const events = [...replay.timeline_events].sort((a, b) => a.sequence_index - b.sequence_index);
  const known = new Map(evidence.entries.map((entry) => [entry.evidence_id, entry]));
  const claims = readClaims(events, sources, known);
  const citedIds = new Set(claims.flatMap((claim) => claim.recordIds));
  const times = events.map((event) => event.timestamp_relative_ms);

  let chapter: ChapterKey = "detection";
  const steps = events.map((event, index): RunStep => {
    // A forensic note belongs wherever the package placed it in sequence.
    chapter = CHAPTERS.find((candidate) => candidate.phases.includes(event.phase))?.key ?? chapter;
    const recordIds = [...event.evidence_ids, ...event.retrieved_doc_ids];
    const entry = known.get(recordIds[0]);
    return {
      index,
      chapter,
      ...stepText(event, entry),
      mark: stepMark(event, entry ? readRecord(entry).shape : null),
      time: formatRecordedTime(event.timestamp_relative_ms),
      tied: event.timestamp_relative_ms !== null && times.filter((time) => time === event.timestamp_relative_ms).length > 1,
      recordIds,
      cited: recordIds.some((id) => citedIds.has(id)),
      reason: event.historical_unavailable_reason,
    };
  });

  const position = (id: string) => {
    const index = steps.findIndex((step) => step.recordIds.includes(id));
    return index < 0 ? steps.length : index;
  };
  const records = [...new Set([...known.keys(), ...citedIds])]
    .map((id): RunRecord => {
      const entry = known.get(id);
      const citedBy = claims.filter((claim) => claim.recordIds.includes(id)).map((claim) => claim.name);
      if (!entry) {
        return {
          id, short: shortId(id), source: "Cited record", title: "This record is not in the package",
          reading: "ARGUS cites this ID, but its content was not published. Nothing is shown in its place.",
          shape: "missing", mark: SHAPE_MARK.missing, citedBy, isContext: false,
        };
      }
      const read = readRecord(entry);
      return {
        id, short: shortId(id), source: TOOL_NAMES[entry.tool_name ?? ""] ?? "Runbook", ...read,
        mark: SHAPE_MARK[read.shape], citedBy, isContext: entry.kind === "retrieved_context",
      };
    })
    .sort((a, b) => position(a.id) - position(b.id));

  const decisionIndex = events.findIndex((event) => event.phase === "approval_or_escalation");
  const status = events[decisionIndex]?.status;
  const account = ACCOUNTS[summary.incident_id as RecordedIncidentId];
  const scored = Object.entries(summary.dimension_matches).filter(([key]) => key !== "overall_real_incident_pass" && key !== "grounding_valid");

  return {
    id: summary.incident_id,
    headline: account.headline,
    line: account.line,
    weak: account.uncertain.map((entry) => entry.text),
    decision: {
      key: status === "approved" ? "approved" : status === "escalated" ? "escalated" : "other",
      kind: status === "approved" ? "human" : status === "escalated" ? "policy" : "unavailable",
      label: status === "approved" ? "Approved, simulated only" : status === "escalated" ? "Escalated by ARGUS" : "No decision recorded",
      text: account.decision,
      stepIndex: decisionIndex < 0 ? steps.length - 1 : decisionIndex,
    },
    score: { correct: scored.filter(([, value]) => value === true).length, total: scored.length },
    steps,
    chapters: CHAPTERS.map(({ key, label }) => ({
      key,
      label,
      steps: steps.filter((step) => step.chapter === key).map((step) => step.index),
    })).filter((entry) => entry.steps.length > 0),
    claims,
    records,
  };
}
