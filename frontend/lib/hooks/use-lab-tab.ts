"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";

/** M10.5 (ARGUS Lab): the five primary tabs, shareable via `?tab=`. Invalid
 * or missing `tab` values fail gracefully to `"grounding"` rather than
 * erroring -- there is no "no tab selected" state. */
export const LAB_TABS = ["grounding", "models", "retrieval", "evaluation", "failure-analysis"] as const;
export type LabTab = (typeof LAB_TABS)[number];
export const DEFAULT_LAB_TAB: LabTab = "grounding";

export const LAB_TAB_LABELS: Record<LabTab, string> = {
  grounding: "Grounding",
  models: "Models",
  retrieval: "Retrieval",
  evaluation: "Evaluation",
  "failure-analysis": "Failure Analysis",
};

function isLabTab(value: string | null): value is LabTab {
  return value !== null && (LAB_TABS as readonly string[]).includes(value);
}

/** One-directional-per-change URL state, matching the existing
 * `useEvidenceGraphUrlState` pattern: the URL's `tab` query param is the
 * only source of truth for which tab is active -- no second store. */
export function useLabTab(): { tab: LabTab; setTab: (tab: LabTab) => void } {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();

  const rawTab = searchParams.get("tab");
  const tab: LabTab = isLabTab(rawTab) ? rawTab : DEFAULT_LAB_TAB;

  const setTab = (next: LabTab) => {
    const params = new URLSearchParams(searchParams.toString());
    params.set("tab", next);
    router.replace(`${pathname}?${params.toString()}`, { scroll: false });
  };

  return { tab, setTab };
}
