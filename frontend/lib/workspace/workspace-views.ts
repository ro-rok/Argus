/**
 * Pure builders for the second set of workspace screens: the approvals
 * queue, the service directory, investigation comparison, the timeline
 * ledger, and the forensic review. Each one reshapes data an existing
 * source already returns; none adds a field, a default, or a verdict.
 */

import type { IncidentRecordDTO } from "@/lib/investigation/incident-types";
import type { IncidentCorpusEntry } from "@/lib/incidents/corpus";
import type { TimelineEntryPresentation } from "@/lib/investigation/projection-types";
import type { MultiScenarioComparisonEntry } from "@/lib/investigation/comparison-types";
import type { ShowcaseIncidentSummary } from "@/lib/investigation/replay-types";
import type { ForensicPackage } from "@/lib/investigation/lab-types";
import type { InvestigationIndexEntry } from "./investigation-index";
import { humanizeField } from "./evidence-analysis";
import { STATUS_LABELS, type StatusValue } from "@/lib/design/semantics";

/* ------------------------------------------------------------------ */
/* Approvals                                                           */
/* ------------------------------------------------------------------ */

function time(value: string | null | undefined): number {
  const parsed = value ? Date.parse(value) : NaN;
  return Number.isNaN(parsed) ? 0 : parsed;
}

export interface ApprovalQueues {
  /** Blocked on a person: oldest first, so the longest wait is on top. */
  pending: IncidentRecordDTO[];
  /** A recorded `approval_decision`, newest first. */
  decided: IncidentRecordDTO[];
}

export function buildApprovalQueues(incidents: IncidentRecordDTO[] | undefined): ApprovalQueues {
  const all = incidents ?? [];
  return {
    pending: all.filter((incident) => incident.status === "pending_approval").sort((a, b) => time(a.updated_at) - time(b.updated_at)),
    decided: all
      .filter((incident) => incident.status !== "pending_approval" && typeof incident.approval_decision === "string" && incident.approval_decision.trim() !== "")
      .sort((a, b) => time(b.updated_at) - time(a.updated_at)),
  };
}

/** A backend record (proposed action, recovery criteria) as display rows.
 * Nested values are stringified, never dropped. */
export function objectRows(record: Record<string, unknown> | null | undefined): { key: string; label: string; value: string }[] {
  if (!record) return [];
  return Object.entries(record)
    .filter(([, value]) => value !== undefined)
    .map(([key, value]) => ({
      key,
      label: humanizeField(key),
      value: value === null ? "null" : typeof value === "object" ? JSON.stringify(value) : String(value),
    }));
}

/* ------------------------------------------------------------------ */
/* Services                                                            */
/* ------------------------------------------------------------------ */

export interface ServiceSummary {
  name: string;
  slug: string;
  investigations: InvestigationIndexEntry[];
  liveCount: number;
  replayCount: number;
  activeCount: number;
  awaitingApprovalCount: number;
  /** Accepted replays whose ARGUS-asserted root cause names this service. */
  rootCauseClaims: string[];
  /** Accepted replays whose ARGUS-asserted symptom names this service. */
  symptomClaims: string[];
  faultClasses: string[];
  evaluation: { passed: number; failed: number };
}

export function serviceSlug(name: string): string {
  return encodeURIComponent(name);
}

export function buildServiceDirectory(entries: InvestigationIndexEntry[], corpus: IncidentCorpusEntry[]): ServiceSummary[] {
  const names = new Set<string>(entries.flatMap((entry) => entry.services));
  for (const entry of corpus) {
    if (entry.rootCauseComponent.available) names.add(entry.rootCauseComponent.value);
    if (entry.symptomComponent.available) names.add(entry.symptomComponent.value);
  }

  return Array.from(names)
    .filter(Boolean)
    .map((name) => {
      const investigations = entries.filter((entry) => entry.services.includes(name));
      const replays = investigations.filter((entry) => entry.source === "replay");
      return {
        name,
        slug: serviceSlug(name),
        investigations,
        liveCount: investigations.filter((entry) => entry.source === "live").length,
        replayCount: replays.length,
        activeCount: investigations.filter((entry) => entry.source === "live" && entry.statusGroup === "active").length,
        awaitingApprovalCount: investigations.filter((entry) => entry.source === "live" && entry.statusGroup === "awaiting_approval").length,
        rootCauseClaims: corpus.filter((entry) => entry.rootCauseComponent.available && entry.rootCauseComponent.value === name).map((entry) => entry.incidentId),
        symptomClaims: corpus.filter((entry) => entry.symptomComponent.available && entry.symptomComponent.value === name).map((entry) => entry.incidentId),
        faultClasses: Array.from(
          new Set(
            corpus
              .filter((entry) => entry.services.includes(name) || (entry.rootCauseComponent.available && entry.rootCauseComponent.value === name))
              .flatMap((entry) => (entry.faultClass.available ? [entry.faultClass.value.label] : [])),
          ),
        ),
        evaluation: {
          passed: replays.filter((entry) => entry.evaluation === "passed").length,
          failed: replays.filter((entry) => entry.evaluation === "failed").length,
        },
      };
    })
    .sort((a, b) => b.investigations.length - a.investigations.length || a.name.localeCompare(b.name));
}

/* ------------------------------------------------------------------ */
/* Compare                                                             */
/* ------------------------------------------------------------------ */

export interface CompareSide {
  entry: IncidentCorpusEntry;
  summary: ShowcaseIncidentSummary | undefined;
  scenario: MultiScenarioComparisonEntry | undefined;
}

export interface CompareRow {
  group: "Overview" | "ARGUS claims" | "Evaluation" | "Grounding" | "Evidence";
  label: string;
  a: string | null;
  b: string | null;
  /** Tone per side for verdict-like rows; null for plain values. */
  tone?: { a: "good" | "bad" | null; b: "good" | "bad" | null };
  differs: boolean;
}

function boolText(value: boolean | null | undefined, yes: string, no: string): string | null {
  return value === null || value === undefined ? null : value ? yes : no;
}

function boolTone(value: boolean | null | undefined): "good" | "bad" | null {
  return value === null || value === undefined ? null : value ? "good" : "bad";
}

function row(group: CompareRow["group"], label: string, a: string | null, b: string | null, tone?: CompareRow["tone"]): CompareRow {
  return { group, label, a, b, tone, differs: (a ?? "") !== (b ?? "") };
}

/** The canonical label for a V3 literal; an unknown literal is kept verbatim. */
function semanticLabel(status: string | null): string | null {
  return status === null ? null : (STATUS_LABELS[status as StatusValue] ?? status);
}

export function buildCompareRows(a: CompareSide, b: CompareSide): CompareRow[] {
  const maybe = <T,>(value: { available: true; value: T } | { available: false }) => (value.available ? value.value : null);
  const rows: CompareRow[] = [
    row("Overview", "Scenario", a.entry.scenarioId, b.entry.scenarioId),
    row("Overview", "Fault class", maybe(a.entry.faultClass)?.label ?? null, maybe(b.entry.faultClass)?.label ?? null),
    row("Overview", "Services", a.entry.services.join(", ") || null, b.entry.services.join(", ") || null),
    row("Overview", "Final ARGUS status", a.entry.argusFinalStatus, b.entry.argusFinalStatus),
    row("Overview", "Production model", maybe(a.entry.productionModel), maybe(b.entry.productionModel)),
    row("ARGUS claims", "Root cause component", maybe(a.entry.rootCauseComponent), maybe(b.entry.rootCauseComponent)),
    row("ARGUS claims", "Symptom component", maybe(a.entry.symptomComponent), maybe(b.entry.symptomComponent)),
    row("ARGUS claims", "Failure mechanism", maybe(a.entry.failureMechanism), maybe(b.entry.failureMechanism)),
    row("Evaluation", "Overall", boolText(a.entry.overallPass, "Pass", "Fail"), boolText(b.entry.overallPass, "Pass", "Fail"), {
      a: boolTone(a.entry.overallPass),
      b: boolTone(b.entry.overallPass),
    }),
  ];

  const dimensionKeys = Array.from(new Set([...Object.keys(a.summary?.dimension_matches ?? {}), ...Object.keys(b.summary?.dimension_matches ?? {})])).sort();
  for (const key of dimensionKeys) {
    const av = a.summary?.dimension_matches?.[key];
    const bv = b.summary?.dimension_matches?.[key];
    const aBool = typeof av === "boolean" ? av : null;
    const bBool = typeof bv === "boolean" ? bv : null;
    rows.push(
      row("Evaluation", humanizeField(key.replace(/_correct$/, "")), boolText(aBool, "Correct", "Incorrect"), boolText(bBool, "Correct", "Incorrect"), {
        a: boolTone(aBool),
        b: boolTone(bBool),
      }),
    );
  }

  const structuralA = maybe(a.entry.structuralGroundingResult);
  const structuralB = maybe(b.entry.structuralGroundingResult);
  rows.push(
    row("Grounding", "Structural (V2)", boolText(structuralA, "Valid", "Invalid"), boolText(structuralB, "Valid", "Invalid"), {
      a: boolTone(structuralA),
      b: boolTone(structuralB),
    }),
    row("Grounding", "Mechanism semantic support (V3)", semanticLabel(maybe(a.entry.semanticGroundingStatus)), semanticLabel(maybe(b.entry.semanticGroundingStatus))),
    row("Evidence", "Tool result events", a.scenario ? String(a.scenario.evidence_coverage.tool_result_events) : null, b.scenario ? String(b.scenario.evidence_coverage.tool_result_events) : null),
    row("Evidence", "Retrieved context events", a.scenario ? String(a.scenario.evidence_coverage.context_retrieved_events) : null, b.scenario ? String(b.scenario.evidence_coverage.context_retrieved_events) : null),
    row("Evidence", "Timeline events", a.scenario ? String(a.scenario.evidence_coverage.total_timeline_events) : null, b.scenario ? String(b.scenario.evidence_coverage.total_timeline_events) : null),
  );
  return rows;
}

/* ------------------------------------------------------------------ */
/* Timeline ledger                                                     */
/* ------------------------------------------------------------------ */

export interface TimelineFilters {
  actor: string;
  phase: string;
  query: string;
  withEvidenceOnly: boolean;
}

export function timelineFacets(entries: TimelineEntryPresentation[]) {
  const count = (values: string[]) => {
    const map = new Map<string, number>();
    for (const value of values) map.set(value, (map.get(value) ?? 0) + 1);
    return Array.from(map.entries()).map(([value, n]) => ({ value, count: n }));
  };
  return {
    actors: count(entries.map((entry) => entry.actor)),
    phases: count(entries.map((entry) => entry.phaseOrEventType)),
  };
}

export function filterTimeline(entries: TimelineEntryPresentation[], filters: TimelineFilters): TimelineEntryPresentation[] {
  const terms = filters.query.toLowerCase().split(/\s+/).filter(Boolean);
  return entries.filter((entry) => {
    if (filters.actor && entry.actor !== filters.actor) return false;
    if (filters.phase && entry.phaseOrEventType !== filters.phase) return false;
    if (filters.withEvidenceOnly && entry.evidenceIds.length === 0) return false;
    if (terms.length === 0) return true;
    const haystack = [entry.title, entry.summary, entry.actor, entry.phaseOrEventType, entry.nodeName ?? ""].join(" ").toLowerCase();
    return terms.every((term) => haystack.includes(term));
  });
}

/* ------------------------------------------------------------------ */
/* Forensic review                                                     */
/* ------------------------------------------------------------------ */

export interface ForensicAnswer {
  key: string;
  question: string;
  /** Verbatim: a boolean, or the raw value when the artifact holds something else. */
  answer: boolean | string;
  /** From `answers_confidence` when the artifact carries one. */
  confidence: string | null;
}

export interface ForensicView {
  runId: string;
  incidentId: string;
  provenance: { label: string; value: string }[];
  answers: ForensicAnswer[];
  notes: string[];
  /** Every other finding, kept verbatim for inspection. */
  additional: { key: string; label: string; value: unknown }[];
}

const FORENSIC_STRUCTURAL_KEYS = new Set(["answers", "answers_confidence", "notes", "forensic_run_id", "incident_id", "chaos_execution_id", "real_incident_run_id", "scenario_id"]);

export function buildForensicView(pkg: ForensicPackage): ForensicView {
  const findings = pkg.findings ?? {};
  const answers = (findings.answers && typeof findings.answers === "object" ? findings.answers : {}) as Record<string, unknown>;
  const confidences = (findings.answers_confidence && typeof findings.answers_confidence === "object" ? findings.answers_confidence : {}) as Record<string, unknown>;
  const notes = Array.isArray(findings.notes) ? findings.notes.filter((note): note is string => typeof note === "string") : [];
  const text = (value: unknown) => (typeof value === "string" && value ? value : null);

  const provenance = [
    { label: "Forensic run", value: pkg.forensic_run_id },
    ...(text(findings.real_incident_run_id) ? [{ label: "Investigation run", value: text(findings.real_incident_run_id)! }] : []),
    ...(text(findings.chaos_execution_id) ? [{ label: "Chaos execution", value: text(findings.chaos_execution_id)! }] : []),
    ...(text(findings.scenario_id) ? [{ label: "Scenario", value: text(findings.scenario_id)! }] : []),
    { label: "Source", value: pkg.source_path },
    { label: "Source SHA-256", value: pkg.source_sha256 },
  ];

  return {
    runId: pkg.forensic_run_id,
    incidentId: pkg.incident_id,
    provenance,
    answers: Object.entries(answers).map(([key, value]) => ({
      key,
      question: humanizeField(key),
      answer: typeof value === "boolean" ? value : JSON.stringify(value),
      confidence: confidences[key] === undefined ? null : String(confidences[key]),
    })),
    notes,
    additional: Object.entries(findings)
      .filter(([key]) => !FORENSIC_STRUCTURAL_KEYS.has(key))
      .map(([key, value]) => ({ key, label: humanizeField(key), value })),
  };
}
