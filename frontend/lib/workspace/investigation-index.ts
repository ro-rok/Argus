/**
 * One searchable index over the two real investigation sources ARGUS has:
 *
 *   - "live": backend-tracked investigations (`GET /incidents`,
 *     `IncidentRecordDTO`), and
 *   - "replay": the accepted, hash-verified showcase corpus
 *     (`IncidentCorpusEntry`, built in `lib/incidents/corpus.ts`).
 *
 * This module is pure. It adds no field either source does not already
 * carry: a value one source lacks is `null`, never a default. The two
 * sources keep distinct status vocabularies; `statusGroup` is only a
 * filtering bucket, and the raw backend status is always kept alongside it.
 */

import type { IncidentRecordDTO } from "@/lib/investigation/incident-types";
import type { IncidentCorpusResult } from "@/lib/incidents/corpus";

export type InvestigationSource = "live" | "replay";

/** Filtering buckets. `active` = queued or investigating. */
export type StatusGroup = "active" | "awaiting_approval" | "completed" | "escalated" | "failed" | "other";

export interface InvestigationIndexEntry {
  id: string;
  source: InvestigationSource;
  title: string;
  summary: string;
  services: string[];
  /** The verbatim status string from the source. */
  rawStatus: string;
  statusGroup: StatusGroup;
  /** Status for `StatusBadge` plus its display label. */
  badge: { status: string; label: string };
  /** Live only, and only when the backend recorded a non-empty value. */
  severity: string | null;
  /** Live only, and only once a hypothesis exists -- a 0 before any
   * hypothesis is "not computed yet", not "zero confidence". */
  confidence: number | null;
  /** Replay only: the accepted evaluation verdict against ground truth. */
  evaluation: "passed" | "failed" | null;
  faultClassLabel: string | null;
  tags: string[];
  createdAt: string | null;
  updatedAt: string | null;
  href: string;
}

const LIVE_STATUS: Record<string, { group: StatusGroup; badge: { status: string; label: string } }> = {
  queued: { group: "active", badge: { status: "unavailable", label: "Queued" } },
  investigating: { group: "active", badge: { status: "running", label: "Investigating" } },
  pending_approval: { group: "awaiting_approval", badge: { status: "pending_human", label: "Awaiting approval" } },
  completed: { group: "completed", badge: { status: "completed", label: "Completed" } },
  escalated: { group: "escalated", badge: { status: "pending_human", label: "Escalated" } },
  failed: { group: "failed", badge: { status: "failed", label: "Failed" } },
};

export const STATUS_GROUP_LABELS: Record<StatusGroup, string> = {
  active: "In progress",
  awaiting_approval: "Awaiting approval",
  completed: "Completed",
  escalated: "Escalated",
  failed: "Failed",
  other: "Other",
};

function classifyStatus(rawStatus: string | null) {
  if (rawStatus && LIVE_STATUS[rawStatus]) return LIVE_STATUS[rawStatus];
  return { group: "other" as StatusGroup, badge: { status: "not_assessable", label: rawStatus ?? "Unknown" } };
}

function firstLine(text: string): string {
  const line = text.split("\n").find((candidate) => candidate.trim().length > 0) ?? "";
  return line.trim();
}

export function liveIncidentToEntry(incident: IncidentRecordDTO): InvestigationIndexEntry {
  const status = classifyStatus(incident.status);
  const hasHypothesis = typeof incident.hypothesis === "string" && incident.hypothesis.trim().length > 0;
  return {
    id: incident.incident_id,
    source: "live",
    title: firstLine(incident.alert_text) || incident.incident_id,
    summary: incident.alert_text,
    services: incident.service ? [incident.service] : [],
    rawStatus: incident.status,
    statusGroup: status.group,
    badge: status.badge,
    severity: incident.severity && incident.severity.trim() ? incident.severity : null,
    confidence: hasHypothesis && Number.isFinite(incident.confidence) ? incident.confidence : null,
    evaluation: null,
    faultClassLabel: null,
    tags: incident.symptoms ?? [],
    createdAt: incident.created_at || null,
    updatedAt: incident.updated_at || null,
    href: `/incidents/${encodeURIComponent(incident.incident_id)}`,
  };
}

export function corpusResultToEntry(result: IncidentCorpusResult): InvestigationIndexEntry | null {
  if (result.status !== "available") return null;
  const entry = result.entry;
  const status = classifyStatus(entry.argusFinalStatus);
  return {
    id: entry.incidentId,
    source: "replay",
    title: entry.title,
    summary: entry.subtitle,
    services: entry.services,
    rawStatus: entry.argusFinalStatus ?? "unknown",
    statusGroup: status.group,
    badge: status.badge,
    severity: null,
    confidence: null,
    evaluation: entry.overallPass === null ? null : entry.overallPass ? "passed" : "failed",
    faultClassLabel: entry.faultClass.available ? entry.faultClass.value.label : null,
    tags: entry.tags,
    createdAt: null,
    updatedAt: null,
    href: entry.theaterHref,
  };
}

function timestamp(value: string | null): number {
  if (!value) return 0;
  const parsed = Date.parse(value);
  return Number.isNaN(parsed) ? 0 : parsed;
}

/** Live first (most recently updated first), then the accepted corpus in
 * manifest order. */
export function buildInvestigationIndex(live: IncidentRecordDTO[] | undefined, corpus: IncidentCorpusResult[]): InvestigationIndexEntry[] {
  const liveEntries = (live ?? []).map(liveIncidentToEntry).sort((a, b) => timestamp(b.updatedAt) - timestamp(a.updatedAt));
  const replayEntries = corpus.map(corpusResultToEntry).filter((entry): entry is InvestigationIndexEntry => entry !== null);
  return [...liveEntries, ...replayEntries];
}

export interface InvestigationFilters {
  q: string;
  source: "all" | InvestigationSource;
  status: "all" | StatusGroup;
  service: string;
}

export const DEFAULT_FILTERS: InvestigationFilters = { q: "", source: "all", status: "all", service: "" };

const SOURCE_VALUES = new Set(["all", "live", "replay"]);
const STATUS_VALUES = new Set(["all", "active", "awaiting_approval", "completed", "escalated", "failed", "other"]);

/** Reads filters from URL params; unknown values fall back to "all" rather
 * than silently filtering to nothing. */
export function parseFilters(params: { get(name: string): string | null }): InvestigationFilters {
  const source = params.get("source") ?? "all";
  const status = params.get("status") ?? "all";
  return {
    q: params.get("q") ?? "",
    source: (SOURCE_VALUES.has(source) ? source : "all") as InvestigationFilters["source"],
    status: (STATUS_VALUES.has(status) ? status : "all") as InvestigationFilters["status"],
    service: params.get("service") ?? "",
  };
}

export function filtersToSearchParams(filters: InvestigationFilters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.q.trim()) params.set("q", filters.q.trim());
  if (filters.source !== "all") params.set("source", filters.source);
  if (filters.status !== "all") params.set("status", filters.status);
  if (filters.service) params.set("service", filters.service);
  return params;
}

export function hasActiveFilters(filters: InvestigationFilters): boolean {
  return Boolean(filters.q.trim()) || filters.source !== "all" || filters.status !== "all" || Boolean(filters.service);
}

/** Every whitespace-separated term must match somewhere (AND semantics),
 * case-insensitively, across id, title, summary, services, fault class,
 * tags, and the status label. */
export function matchesQuery(entry: InvestigationIndexEntry, query: string): boolean {
  const terms = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (terms.length === 0) return true;
  const haystack = [entry.id, entry.title, entry.summary, entry.faultClassLabel ?? "", entry.badge.label, ...entry.services, ...entry.tags]
    .join(" \u0000 ")
    .toLowerCase();
  return terms.every((term) => haystack.includes(term));
}

export function filterInvestigations(entries: InvestigationIndexEntry[], filters: InvestigationFilters): InvestigationIndexEntry[] {
  return entries.filter(
    (entry) =>
      (filters.source === "all" || entry.source === filters.source) &&
      (filters.status === "all" || entry.statusGroup === filters.status) &&
      (!filters.service || entry.services.includes(filters.service)) &&
      matchesQuery(entry, filters.q),
  );
}

export function collectServices(entries: InvestigationIndexEntry[]): string[] {
  return Array.from(new Set(entries.flatMap((entry) => entry.services))).sort((a, b) => a.localeCompare(b));
}

export interface LiveStatusCounts {
  total: number;
  active: number;
  awaitingApproval: number;
  escalated: number;
  failed: number;
  completed: number;
}

export function countLiveStatuses(entries: InvestigationIndexEntry[]): LiveStatusCounts {
  const live = entries.filter((entry) => entry.source === "live");
  const count = (group: StatusGroup) => live.filter((entry) => entry.statusGroup === group).length;
  return {
    total: live.length,
    active: count("active"),
    awaitingApproval: count("awaiting_approval"),
    escalated: count("escalated"),
    failed: count("failed"),
    completed: count("completed"),
  };
}

/** "3m ago" style relative time against an explicit `now`, so it is
 * deterministic in tests. Returns null for a missing/unparseable value. */
export function formatRelativeTime(value: string | null, now: number): string | null {
  if (!value) return null;
  const then = Date.parse(value);
  if (Number.isNaN(then)) return null;
  const seconds = Math.max(0, Math.round((now - then) / 1000));
  if (seconds < 45) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.round(hours / 24);
  if (days < 30) return `${days}d ago`;
  return new Date(then).toISOString().slice(0, 10);
}

/** Confidence is a 0..1 value on the backend. Anything outside that range
 * is shown verbatim rather than rescaled into a misleading percentage. */
export function formatConfidence(value: number | null): string | null {
  if (value === null || !Number.isFinite(value)) return null;
  if (value >= 0 && value <= 1) return `${Math.round(value * 100)}%`;
  return String(value);
}
