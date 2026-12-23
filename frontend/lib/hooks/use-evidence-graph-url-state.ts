"use client";

import { useEffect, useRef } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useInvestigationTheaterStore, type TheaterView } from "@/stores/investigation-theater";

/** The store's `TheaterView` values are `snake_case` (matching the rest of
 * the codebase's internal vocabulary); the URL uses the hyphenated spelling
 * from the ROADMAP's own deep-link example
 * (`?view=evidence-graph&claim=failure_mechanism`). Both directions are
 * mapped explicitly here rather than assuming they're interchangeable. */
const VIEW_TO_URL_PARAM: Record<TheaterView, string> = {
  investigation: "investigation",
  timeline: "timeline",
  evidence: "evidence",
  evidence_graph: "evidence-graph",
  forensics: "forensics",
  report: "report",
};
const URL_PARAM_TO_VIEW: Record<string, TheaterView> = {
  investigation: "investigation",
  timeline: "timeline",
  evidence: "evidence",
  "evidence-graph": "evidence_graph",
  forensics: "forensics",
  report: "report",
};

/**
 * M10.4 Phase G deep-link: `?view=evidence-graph&claim=failure_mechanism`.
 * One-directional hydration on mount/incident-change (URL -> store), then
 * store -> URL afterward, mirroring the existing `setActiveIncident` reset
 * pattern rather than introducing a second source of truth for view/claim
 * selection (`stores/investigation-theater.ts` remains the only owner).
 */
export function useEvidenceGraphUrlState(incidentId: string) {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();

  // Subscribed only so the store -> URL effect re-runs when they change; the
  // effect itself reads the live values via getState() (see below).
  const viewDep = useInvestigationTheaterStore((state) => state.view);
  const claimDep = useInvestigationTheaterStore((state) => state.selectedClaimField);
  const setView = useInvestigationTheaterStore((state) => state.setView);
  const selectClaim = useInvestigationTheaterStore((state) => state.selectClaim);

  const hydratedIncidentId = useRef<string | null>(null);

  // URL -> store, once per incident (after setActiveIncident's own reset).
  useEffect(() => {
    if (hydratedIncidentId.current === incidentId) return;
    hydratedIncidentId.current = incidentId;

    const viewParam = searchParams.get("view");
    if (viewParam && viewParam in URL_PARAM_TO_VIEW) {
      setView(URL_PARAM_TO_VIEW[viewParam]);
    }
    const claimParam = searchParams.get("claim");
    if (claimParam) {
      selectClaim(claimParam);
    }
    // Intentionally runs only when `incidentId` changes -- re-running on every
    // `searchParams` change would fight the store -> URL sync effect below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [incidentId]);

  // store -> URL.
  useEffect(() => {
    if (hydratedIncidentId.current !== incidentId) return;

    // Read the store directly rather than this render's `view` closure. In
    // the commit where URL -> store hydration just ran (and again under
    // StrictMode's effect replay), the closure still holds the
    // PRE-hydration view, and writing it back would strip the `?view=` param
    // that was just read. Zustand's `set` is synchronous, so `getState()` is
    // already current here.
    const { view, selectedClaimField } = useInvestigationTheaterStore.getState();

    const params = new URLSearchParams(searchParams.toString());
    // The default surface keeps a clean URL; every other view deep-links.
    if (view !== "investigation") {
      params.set("view", VIEW_TO_URL_PARAM[view]);
    } else {
      params.delete("view");
    }
    if (view === "evidence_graph" && selectedClaimField) {
      params.set("claim", selectedClaimField);
    } else {
      params.delete("claim");
    }

    const nextQuery = params.toString();
    const currentQuery = searchParams.toString();
    if (nextQuery === currentQuery) return;

    router.replace(nextQuery ? `${pathname}?${nextQuery}` : pathname, { scroll: false });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [viewDep, claimDep, incidentId]);
}
