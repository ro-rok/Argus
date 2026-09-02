"use client";

import type { ComponentType } from "react";
import {
  DEFAULT_INCIDENTS_VIEW,
  INCIDENTS_VIEWS,
  INCIDENTS_VIEW_LABELS,
  useIncidentsView,
  type IncidentsView,
} from "@/lib/hooks/use-incidents-view";
import { RouteViewSwitcher, type RouteView } from "@/components/primitives/route-view-switcher";
import { AllIncidentsView } from "./all-incidents-view";
import { EngineeringEvolutionView } from "./engineering-evolution-view";
import { FaultClassesView } from "./fault-classes-view";

const VIEW_PANELS: Record<IncidentsView, ComponentType> = {
  all: AllIncidentsView,
  "engineering-evolution": EngineeringEvolutionView,
  "fault-classes": FaultClassesView,
};

const VIEWS: RouteView<IncidentsView>[] = INCIDENTS_VIEWS.map((id) => ({
  id,
  label: INCIDENTS_VIEW_LABELS[id],
}));

/**
 * M10.7 / Phase 5: the `/incidents` corpus shell. Exactly three primary
 * views, URL shareable via `?view=`, invalid values fail gracefully to All
 * Incidents. Every view opens the same existing Investigation Theater at
 * `/incidents/{incident_id}`; this shell only decides which editorial lens
 * is active, it never renders incident detail itself. The tab semantics now
 * come from the shared `RouteViewSwitcher` (also used by `/lab`).
 */
export function IncidentsCorpusShell() {
  const { view, setView } = useIncidentsView();
  const ActivePanel = VIEW_PANELS[view] ?? VIEW_PANELS[DEFAULT_INCIDENTS_VIEW];

  return (
    <RouteViewSwitcher
      label="Incident corpus views"
      idPrefix="incidents"
      views={VIEWS}
      activeView={view}
      onSelect={setView}
      className="pb-24"
    >
      <ActivePanel />
    </RouteViewSwitcher>
  );
}
