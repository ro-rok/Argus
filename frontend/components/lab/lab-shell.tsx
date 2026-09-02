"use client";

import type { ComponentType } from "react";
import { DEFAULT_LAB_TAB, LAB_TABS, LAB_TAB_LABELS, useLabTab, type LabTab } from "@/lib/hooks/use-lab-tab";
import { RouteViewSwitcher, type RouteView } from "@/components/primitives/route-view-switcher";
import { GroundingTab } from "./grounding-tab";
import { ModelsTab } from "./models-tab";
import { RetrievalTab } from "./retrieval-tab";
import { EvaluationTab } from "./evaluation-tab";
import { FailureAnalysisTab } from "./failure-analysis-tab";

const TAB_PANELS: Record<LabTab, ComponentType> = {
  grounding: GroundingTab,
  models: ModelsTab,
  retrieval: RetrievalTab,
  evaluation: EvaluationTab,
  "failure-analysis": FailureAnalysisTab,
};

const VIEWS: RouteView<LabTab>[] = LAB_TABS.map((id) => ({ id, label: LAB_TAB_LABELS[id] }));

/** M10.5 / Phase 5: the Lab shell -- exactly five primary tabs, URL-shareable
 * via `?tab=`, invalid values fail gracefully to the default. Tab semantics
 * now come from the shared `RouteViewSwitcher` (also used by `/incidents`);
 * full WAI-ARIA tabs keyboard behaviour is preserved. */
export function LabShell() {
  const { tab, setTab } = useLabTab();
  const ActivePanel = TAB_PANELS[tab] ?? TAB_PANELS[DEFAULT_LAB_TAB];

  return (
    <RouteViewSwitcher
      label="ARGUS Lab sections"
      idPrefix="lab"
      views={VIEWS}
      activeView={tab}
      onSelect={setTab}
      className="pb-24"
      rail={
        <span className="font-mono text-[0.65rem] uppercase tracking-[0.12em]">
          Frozen accepted artifacts &middot; unavailable shown honestly
        </span>
      }
    >
      <ActivePanel />
    </RouteViewSwitcher>
  );
}
