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
  evidence_graph: "evidence-graph",
};
const URL_PARAM_TO_VIEW: Record<string, TheaterView> = {
  investigation: "investigation",
  "evidence-graph": "evidence_graph",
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

  const view = useInvestigationTheaterStore((state) => state.view);
  const selectedClaimField = useInvestigationTheaterStore((state) => state.selectedClaimField);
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

  // store -> URL, skipped on the render that just hydrated from the URL.
  useEffect(() => {
    if (hydratedIncidentId.current !== incidentId) return;

    const params = new URLSearchParams(searchParams.toString());
    if (view === "evidence_graph") {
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
  }, [view, selectedClaimField, incidentId]);
}
