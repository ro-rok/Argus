"use client";

import { useRef, type ComponentType, type KeyboardEvent } from "react";
import { DEFAULT_INCIDENTS_VIEW, INCIDENTS_VIEWS, INCIDENTS_VIEW_LABELS, useIncidentsView, type IncidentsView } from "@/lib/hooks/use-incidents-view";
import { SlideWorkspaceChange } from "@/components/motion/primitives";
import { cn } from "@/lib/utils";
import { AllIncidentsView } from "./all-incidents-view";
import { EngineeringEvolutionView } from "./engineering-evolution-view";
import { FaultClassesView } from "./fault-classes-view";

const VIEW_PANELS: Record<IncidentsView, ComponentType> = {
  all: AllIncidentsView,
  "engineering-evolution": EngineeringEvolutionView,
  "fault-classes": FaultClassesView,
};

/**
 * M10.7: the `/incidents` corpus shell, exactly three primary views, URL
 * shareable via `?view=`, invalid values fail gracefully to All Incidents.
 * Every view opens the same existing Investigation Theater at
 * `/incidents/{incident_id}`; this shell only decides which editorial lens
 * is active, it never renders incident detail itself.
 */
export function IncidentsCorpusShell() {
  const { view, setView } = useIncidentsView();
  const tabRefs = useRef<Record<string, HTMLButtonElement | null>>({});

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    let nextIndex: number | null = null;
    if (event.key === "ArrowRight") nextIndex = (index + 1) % INCIDENTS_VIEWS.length;
    else if (event.key === "ArrowLeft") nextIndex = (index - 1 + INCIDENTS_VIEWS.length) % INCIDENTS_VIEWS.length;
    else if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = INCIDENTS_VIEWS.length - 1;
    if (nextIndex === null) return;

    event.preventDefault();
    const nextView = INCIDENTS_VIEWS[nextIndex];
    setView(nextView);
    tabRefs.current[nextView]?.focus();
  };

  const ActivePanel = VIEW_PANELS[view] ?? VIEW_PANELS[DEFAULT_INCIDENTS_VIEW];

  return (
    <div className="flex flex-col gap-8 pb-24">
      <div role="tablist" aria-label="Incident corpus views" className="flex flex-wrap gap-2 border-b border-border-subtle pb-3">
        {INCIDENTS_VIEWS.map((v, index) => {
          const isActive = v === view;
          return (
            <button
              key={v}
              ref={(element) => {
                tabRefs.current[v] = element;
              }}
              role="tab"
              id={`incidents-tab-${v}`}
              aria-selected={isActive}
              aria-controls={`incidents-panel-${v}`}
              tabIndex={isActive ? 0 : -1}
              type="button"
              onClick={() => setView(v)}
              onKeyDown={(event) => handleKeyDown(event, index)}
              className={cn(
                "rounded-md border px-3 py-2 font-mono text-sm uppercase tracking-wide transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
                isActive ? "border-border-strong bg-surface text-text-primary" : "border-transparent text-text-muted hover:text-text-primary",
              )}
            >
              {INCIDENTS_VIEW_LABELS[v]}
            </button>
          );
        })}
      </div>

      <div id={`incidents-panel-${view}`} role="tabpanel" aria-labelledby={`incidents-tab-${view}`} tabIndex={0}>
        <SlideWorkspaceChange motionKey={view}>
          <ActivePanel />
        </SlideWorkspaceChange>
      </div>
    </div>
  );
}
