/**
 * M10.8 Phase N: a small, deterministic "related accepted replay" lookup,
 * built entirely on top of `lib/incidents/corpus.ts`'s existing, already-
 * accepted `IncidentCorpusEntry.services` field. No recommendation engine,
 * no text similarity, no ranking model: a submitted service either matches
 * (case-insensitively, exact or substring) one of the five real showcase
 * incidents' recorded services, or it does not, and this returns an honest
 * `unavailable` when it does not. Used only where the user has already
 * given ARGUS a real `service` value (the investigation submission form),
 * never fabricated from an incident ID or guessed from other UI state.
 */

import type { IncidentCorpusResult } from "./corpus";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";

export interface RelatedReplaySuggestion {
  incidentId: string;
  title: string;
  href: string;
}

function normalizes(a: string, b: string): boolean {
  const left = a.trim().toLowerCase();
  const right = b.trim().toLowerCase();
  if (!left || !right) return false;
  return left === right || left.includes(right) || right.includes(left);
}

export function findRelatedReplay(service: string, results: IncidentCorpusResult[]): Maybe<RelatedReplaySuggestion> {
  const trimmed = service.trim();
  if (!trimmed) {
    return unavailable("No service was provided to match against the accepted investigation corpus.");
  }
  for (const result of results) {
    if (result.status !== "available") continue;
    const match = result.entry.services.some((candidate) => normalizes(candidate, trimmed));
    if (match) {
      return available({ incidentId: result.entry.incidentId, title: result.entry.title, href: result.entry.theaterHref });
    }
  }
  return unavailable(`No accepted investigation in the corpus shares the "${trimmed}" service family.`);
}
