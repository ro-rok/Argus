"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";

/** M10.7: the three primary `/incidents` views, shareable via `?view=`.
 * Missing or invalid `view` values fail gracefully to `"all"`: there is no
 * "no view selected" state, matching the existing `useLabTab` pattern. */
export const INCIDENTS_VIEWS = ["all", "engineering-evolution", "fault-classes"] as const;
export type IncidentsView = (typeof INCIDENTS_VIEWS)[number];
export const DEFAULT_INCIDENTS_VIEW: IncidentsView = "all";

export const INCIDENTS_VIEW_LABELS: Record<IncidentsView, string> = {
  all: "All Incidents",
  "engineering-evolution": "Engineering Evolution",
  "fault-classes": "Fault Classes",
};

function isIncidentsView(value: string | null): value is IncidentsView {
  return value !== null && (INCIDENTS_VIEWS as readonly string[]).includes(value);
}

/** One directional per change URL state: the URL's `view` query param is the
 * only source of truth for which view is active, matching the existing
 * `useLabTab`/`useEvidenceGraphUrlState` pattern rather than a second store. */
export function useIncidentsView(): { view: IncidentsView; setView: (view: IncidentsView) => void } {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();

  const rawView = searchParams.get("view");
  const view: IncidentsView = isIncidentsView(rawView) ? rawView : DEFAULT_INCIDENTS_VIEW;

  const setView = (next: IncidentsView) => {
    const params = new URLSearchParams(searchParams.toString());
    if (next === DEFAULT_INCIDENTS_VIEW) {
      params.delete("view");
    } else {
      params.set("view", next);
    }
    const query = params.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  };

  return { view, setView };
}
