"use client";

import { useMemo } from "react";
import { useIncidentsList } from "@/lib/hooks/use-incidents-list";
import { useIncidentCorpus } from "@/lib/hooks/use-incident-corpus";
import { useHasMounted } from "@/lib/hooks/use-has-mounted";
import { isApiBaseUrlConfigured } from "@/lib/env/client";
import { InvestigationApiError } from "@/lib/api/investigations";
import { buildInvestigationIndex, type InvestigationIndexEntry } from "@/lib/workspace/investigation-index";

export type LiveSourceState =
  | { state: "unconfigured"; reason: string }
  | { state: "loading" }
  | { state: "error"; reason: string }
  | { state: "ready"; count: number };

export interface InvestigationIndexState {
  entries: InvestigationIndexEntry[];
  live: LiveSourceState;
  corpus: { isLoading: boolean; isError: boolean };
  /** True until both sources have settled (successfully or not). */
  isLoading: boolean;
}

/** Why the live investigations are not listed. A backend that answered with a
 * refusal was reached, so its own reason is shown. */
export function liveListFailure(error: unknown): string {
  return error instanceof InvestigationApiError && error.status !== 0 && error.status !== 502
    ? `Live investigations could not be listed: ${error.message}`
    : "The ARGUS backend could not be reached, so live investigations cannot be listed. Accepted replays are unaffected.";
}

/** Combines the two existing data paths (live backend list + accepted
 * corpus) into one index. Adds no fetch path of its own: both queries share
 * their cache keys with every other consumer. A failure in one source never
 * hides the other. */
export function useInvestigationIndex(): InvestigationIndexState {
  const hasMounted = useHasMounted();
  const configured = isApiBaseUrlConfigured();
  const liveQuery = useIncidentsList({ enabled: configured });
  const corpus = useIncidentCorpus();

  const entries = useMemo(() => buildInvestigationIndex(liveQuery.data, corpus.results), [liveQuery.data, corpus.results]);

  // On the server (and the first client render) React Query reports a
  // not-yet-started query as pending-but-idle, i.e. not loading. Hold every
  // consumer on its loading state until mount so server and client markup
  // match, the same gate `useHasMounted` documents.
  if (!hasMounted) {
    return { entries: [], live: { state: "loading" }, corpus: { isLoading: true, isError: false }, isLoading: true };
  }

  let live: LiveSourceState;
  if (!configured) {
    live = { state: "unconfigured", reason: "The ARGUS backend is not configured for this deployment, so live investigations cannot be listed." };
  } else if (liveQuery.isLoading) {
    live = { state: "loading" };
  } else if (liveQuery.isError) {
    live = { state: "error", reason: liveListFailure(liveQuery.error) };
  } else {
    live = { state: "ready", count: liveQuery.data?.length ?? 0 };
  }

  return {
    entries,
    live,
    corpus: { isLoading: corpus.isLoading, isError: corpus.isError },
    isLoading: live.state === "loading" || corpus.isLoading,
  };
}
