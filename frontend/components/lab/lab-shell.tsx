"use client";

import { useRef, type ComponentType, type KeyboardEvent } from "react";
import { DEFAULT_LAB_TAB, LAB_TABS, LAB_TAB_LABELS, useLabTab, type LabTab } from "@/lib/hooks/use-lab-tab";
import { SlideWorkspaceChange } from "@/components/motion/primitives";
import { cn } from "@/lib/utils";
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

/** M10.5 Phase A/J: the Lab shell -- exactly five primary tabs, URL-shareable
 * via `?tab=`, invalid values fail gracefully to the default. Full WAI-ARIA
 * tabs keyboard semantics (roving tabindex, Arrow/Home/End navigation). */
export function LabShell() {
  const { tab, setTab } = useLabTab();
  const tabRefs = useRef<Record<string, HTMLButtonElement | null>>({});

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    let nextIndex: number | null = null;
    if (event.key === "ArrowRight") nextIndex = (index + 1) % LAB_TABS.length;
    else if (event.key === "ArrowLeft") nextIndex = (index - 1 + LAB_TABS.length) % LAB_TABS.length;
    else if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = LAB_TABS.length - 1;
    if (nextIndex === null) return;

    event.preventDefault();
    const nextTab = LAB_TABS[nextIndex];
    setTab(nextTab);
    tabRefs.current[nextTab]?.focus();
  };

  const ActivePanel = TAB_PANELS[tab] ?? TAB_PANELS[DEFAULT_LAB_TAB];

  return (
    <div className="flex flex-col gap-8 pb-24">
      <div role="tablist" aria-label="ARGUS Lab sections" className="flex flex-wrap gap-2 border-b border-border-subtle pb-3">
        {LAB_TABS.map((t, index) => {
          const isActive = t === tab;
          return (
            <button
              key={t}
              ref={(element) => {
                tabRefs.current[t] = element;
              }}
              role="tab"
              id={`lab-tab-${t}`}
              aria-selected={isActive}
              aria-controls={`lab-panel-${t}`}
              tabIndex={isActive ? 0 : -1}
              type="button"
              onClick={() => setTab(t)}
              onKeyDown={(event) => handleKeyDown(event, index)}
              className={cn(
                "rounded-md border px-3 py-2 font-mono text-sm uppercase tracking-wide transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
                isActive ? "border-border-strong bg-surface text-text-primary" : "border-transparent text-text-muted hover:text-text-primary",
              )}
            >
              {LAB_TAB_LABELS[t]}
            </button>
          );
        })}
      </div>

      <div id={`lab-panel-${tab}`} role="tabpanel" aria-labelledby={`lab-tab-${tab}`} tabIndex={0}>
        <SlideWorkspaceChange motionKey={tab}>
          <ActivePanel />
        </SlideWorkspaceChange>
      </div>
    </div>
  );
}
