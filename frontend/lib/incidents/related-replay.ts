/**
 * M10.8 Phase N (tightened in the M10.8 correction pass): a small,
 * deterministic "related accepted replay" lookup, built entirely on top of
 * `lib/incidents/corpus.ts`'s existing, already-accepted
 * `IncidentCorpusEntry.services` field. No recommendation engine, no text
 * similarity, no ranking model: a submitted service either equals (after
 * trimming and lowercasing, or through one of the explicit aliases defined
 * in `SERVICE_ALIASES` below) one of the five real showcase incidents'
 * recorded services, or it does not, and this returns an honest
 * `unavailable` when it does not. Used only where the user has already
 * given ARGUS a real `service` value (the investigation submission form),
 * never fabricated from an incident ID or guessed from other UI state.
 *
 * Correction: an earlier version matched on bidirectional substring
 * containment ("checkout" matches "checkout-service-v2" matches
 * "checkout-service-v2-canary"), which could accidentally match a generic
 * service fragment against several unrelated accepted incidents. Matching
 * is now exact, normalized equality only, so a suggested replay is one this
 * function can actually prove is the same recorded service, never merely a
 * plausible-looking one.
 */

import { InvestigationApiError } from "@/lib/api/investigations";
import type { IncidentCorpusResult } from "./corpus";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";

export interface RelatedReplaySuggestion {
  incidentId: string;
  title: string;
  href: string;
}

/** Explicit, deliberately defined aliases only, never inferred from
 * substring containment. Empty until a real alias is deliberately needed;
 * an entry here means "the key and the value are known, by design, to name
 * the same service", e.g. a future `checkout: "checkout-service"`. */
const SERVICE_ALIASES: Readonly<Record<string, string>> = {};

function normalizeService(value: string): string {
  return value.trim().toLowerCase();
}

function resolveServiceIdentity(value: string): string {
  const normalized = normalizeService(value);
  return SERVICE_ALIASES[normalized] ?? normalized;
}

function isSameRecordedService(a: string, b: string): boolean {
  const left = resolveServiceIdentity(a);
  const right = resolveServiceIdentity(b);
  if (!left || !right) return false;
  return left === right;
}

export function findRelatedReplay(service: string, results: IncidentCorpusResult[]): Maybe<RelatedReplaySuggestion> {
  const trimmed = service.trim();
  if (!trimmed) {
    return unavailable("No service was provided to match against the accepted investigation corpus.");
  }
  for (const result of results) {
    if (result.status !== "available") continue;
    const match = result.entry.services.some((candidate) => isSameRecordedService(candidate, trimmed));
    if (match) {
      return available({ incidentId: result.entry.incidentId, title: result.entry.title, href: result.entry.theaterHref });
    }
  }
  return unavailable(`No accepted investigation in the corpus records the exact service "${trimmed}".`);
}

/** The eligibility contract for offering a related replay at all, separate
 * from whether a matching service exists. A related replay is only ever
 * relevant when the reason submission failed is itself plausibly a real
 * provider/service-level failure (the live backend or its investigation
 * queue could not be reached), never for every possible error: a 409
 * duplicate-incident conflict, a client-side validation failure, or an
 * arbitrary internal error says nothing about whether a related accepted
 * investigation exists, so none of those make a replay suggestion eligible. */
export function isRelatedReplayEligible(error: unknown): boolean {
  if (!(error instanceof InvestigationApiError)) return false;
  return error.status === 502 || error.status === 503;
}
