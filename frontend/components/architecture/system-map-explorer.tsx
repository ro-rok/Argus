"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { CardTitle, MetaLabel, Body, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { FadeInNewData } from "@/components/motion/primitives";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useReducedMotionSafe } from "@/lib/hooks/use-reduced-motion-safe";
import { cn } from "@/lib/utils";
import {
  ARCHITECTURE_COMPONENTS,
  ARCHITECTURE_FLOW,
  ARCHITECTURE_FUTURE_WORK,
  ARCHITECTURE_SECTIONS,
  type ArchitectureComponent,
  type ArchitectureFlowStep,
} from "@/lib/architecture/system-map";

/**
 * M10.6 / Phase 5: `/architecture` as a real system map, not a list of
 * cards. Three registered panels, in "split-layout-technical" order:
 *
 *   1. Flow spine  - the 10 ordered steps an alert actually travels, as a
 *      numbered rail with a continuous 1px guide. This is the honest data
 *      flow; it reads top to bottom with no interaction required.
 *   2. Layer map   - the 7 architectural layers (entry, graph, retrieval,
 *      persistence, human control, grounding, memory) as framed rows, each
 *      holding its real component nodes.
 *   3. Inspector   - one shared detail surface for the selected component.
 *
 * Selecting a flow step or a component node clarifies the relationship
 * between the two columns: 1px SVG connectors are drawn from the active step
 * to the component nodes that back it (desktop only, measured once per
 * selection/resize, no animation frame loop, fully removable). Selection
 * never uses a semantic colour and never animates an unrelated node. Story
 * and Engineering mode read the exact same `ArchitectureComponent` record;
 * Engineering mode additionally reveals the implementation path, contract,
 * and evidence.
 */

interface Connector {
  id: string;
  d: string;
}

function useConnectors(
  containerRef: React.RefObject<HTMLDivElement | null>,
  activeStep: ArchitectureFlowStep | null,
) {
  const [connectors, setConnectors] = useState<Connector[]>([]);

  const measure = useCallback(() => {
    const container = containerRef.current;
    if (!container || !activeStep || typeof window === "undefined" || window.innerWidth < 1024) {
      setConnectors([]);
      return;
    }
    const base = container.getBoundingClientRect();
    const stepEl = container.querySelector<HTMLElement>(`[data-flow-step="${activeStep.id}"]`);
    if (!stepEl) {
      setConnectors([]);
      return;
    }
    const stepRect = stepEl.getBoundingClientRect();
    const startX = stepRect.right - base.left;
    const startY = stepRect.top - base.top + stepRect.height / 2;

    const next: Connector[] = [];
    for (const componentId of activeStep.componentIds) {
      const nodeEl = container.querySelector<HTMLElement>(`[data-node-id="${componentId}"]`);
      if (!nodeEl) continue;
      const nodeRect = nodeEl.getBoundingClientRect();
      const endX = nodeRect.left - base.left;
      const endY = nodeRect.top - base.top + nodeRect.height / 2;
      const midX = startX + Math.max(24, (endX - startX) / 2);
      next.push({
        id: `${activeStep.id}-${componentId}`,
        d: `M ${startX} ${startY} C ${midX} ${startY}, ${midX} ${endY}, ${endX} ${endY}`,
      });
    }
    setConnectors(next);
  }, [containerRef, activeStep]);

  useEffect(() => {
    measure();
    const container = containerRef.current;
    if (!container || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(() => measure());
    observer.observe(container);
    return () => observer.disconnect();
  }, [measure, containerRef]);

  return connectors;
}

function FlowSpine({
  steps,
  selectedComponentId,
  onSelectStep,
}: {
  steps: ArchitectureFlowStep[];
  selectedComponentId: string;
  onSelectStep: (step: ArchitectureFlowStep) => void;
}) {
  return (
    <ol className="relative flex flex-col border-l border-rule-standard">
      {steps.map((step, index) => {
        const isActive = step.componentIds.includes(selectedComponentId);
        return (
          <li key={step.id} data-flow-step={step.id}>
            <button
              type="button"
              aria-pressed={isActive}
              onClick={() => onSelectStep(step)}
              className={cn(
                "group flex w-full items-start gap-3 py-2.5 pl-4 pr-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
                isActive ? "bg-surface-selected" : "hover:bg-surface-rail",
              )}
            >
              <span
                className={cn(
                  "-ml-[1.4rem] mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full border font-mono text-[0.65rem] tabular-nums",
                  isActive
                    ? "border-rule-emphasized bg-bg-base text-text-primary"
                    : "border-rule-standard bg-bg-base text-text-muted",
                )}
              >
                {String(index + 1).padStart(2, "0")}
              </span>
              <span className="flex flex-col gap-0.5">
                <span className={cn("text-sm font-medium", isActive ? "text-text-primary" : "text-text-secondary")}>{step.label}</span>
                <Caption className="text-xs">{step.storyDescription}</Caption>
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}

function LayerRow({
  title,
  framing,
  children,
}: {
  title: string;
  framing: string;
  children: React.ReactNode;
}) {
  return (
    <section className="frame-brackets relative border border-rule-standard bg-surface-field/60 p-4">
      <div className="flex flex-col gap-3">
        <div className="flex flex-col gap-1">
          <MetaLabel className="text-[0.65rem] text-text-muted">{title}</MetaLabel>
          <Caption className="text-xs">{framing}</Caption>
        </div>
        <div className="flex flex-wrap gap-2">{children}</div>
      </div>
    </section>
  );
}

function ComponentNode({
  component,
  isSelected,
  onSelect,
}: {
  component: ArchitectureComponent;
  isSelected: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      data-node-id={component.id}
      aria-pressed={isSelected}
      onClick={onSelect}
      className={cn(
        "flex max-w-[15rem] flex-col gap-1 border-l-2 px-3 py-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
        isSelected
          ? "border-l-text-primary bg-surface-selected"
          : "border-l-rule-standard bg-surface-rail hover:border-l-rule-emphasized",
      )}
    >
      <span className={cn("text-sm font-medium", isSelected ? "text-text-primary" : "text-text-secondary")}>{component.label}</span>
      <span className="text-xs leading-snug text-text-muted">{component.storySummary}</span>
    </button>
  );
}

function EvidenceList({ evidence }: { evidence: ArchitectureComponent["evidence"] }) {
  return (
    <ul className="flex flex-col gap-1.5">
      {evidence.map((ref) => (
        <li key={ref.path} className="flex flex-col gap-0.5">
          <Caption className="text-xs">{ref.label}</Caption>
          <IdentifierLabel className="break-all">{ref.path}</IdentifierLabel>
        </li>
      ))}
    </ul>
  );
}

function DetailPanel({ component, stepLabels }: { component: ArchitectureComponent; stepLabels: string[] }) {
  const { isEngineering } = usePresentationMode();
  const section = ARCHITECTURE_SECTIONS.find((s) => s.id === component.section);

  return (
    <FadeInNewData
      motionKey={component.id}
      className="flex flex-col gap-5 border border-rule-standard bg-surface-inspector p-5"
    >
      <div className="flex flex-col gap-1">
        {section ? <MetaLabel className="text-[0.65rem] text-text-muted">{section.title}</MetaLabel> : null}
        <CardTitle>{component.label}</CardTitle>
        <MetaLabel className="text-[0.6rem] text-text-muted">Implemented &middot; backed by a real path</MetaLabel>
      </div>

      <Body className="text-sm">{component.storySummary}</Body>

      {stepLabels.length > 0 ? (
        <div className="flex flex-col gap-1 border-t border-rule-standard pt-3">
          <MetaLabel className="text-[0.65rem] text-text-muted">In the investigation flow</MetaLabel>
          <Caption className="text-xs">{stepLabels.join(" · ")}</Caption>
        </div>
      ) : null}

      {isEngineering ? (
        <div className="flex flex-col gap-4 border-t border-rule-standard pt-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-0.5">
              <MetaLabel className="text-[0.65rem]">Responsibility</MetaLabel>
              <Caption className="text-xs text-text-secondary">{component.responsibility}</Caption>
            </div>
            <div className="flex flex-col gap-0.5">
              <MetaLabel className="text-[0.65rem]">Implementation</MetaLabel>
              <IdentifierLabel className="break-all">{component.implementationPath}</IdentifierLabel>
            </div>
            <div className="flex flex-col gap-0.5">
              <MetaLabel className="text-[0.65rem]">Runtime role</MetaLabel>
              <Caption className="text-xs text-text-secondary">{component.runtimeRole}</Caption>
            </div>
            <div className="flex flex-col gap-0.5">
              <MetaLabel className="text-[0.65rem]">Data owned</MetaLabel>
              <Caption className="text-xs text-text-secondary">{component.dataOwned}</Caption>
            </div>
          </div>
          <div className="flex flex-col gap-0.5">
            <MetaLabel className="text-[0.65rem]">Contract</MetaLabel>
            <Caption className="text-xs text-text-secondary">{component.contract}</Caption>
          </div>
          {component.knownLimitation ? (
            <div className="flex flex-col gap-0.5 border-l-2 border-semantic-insufficient/60 pl-3">
              <MetaLabel className="text-[0.65rem] text-semantic-insufficient">Known limitation</MetaLabel>
              <Caption className="text-xs text-text-secondary">{component.knownLimitation}</Caption>
            </div>
          ) : null}
          <div className="flex flex-col gap-1.5 border-t border-rule-standard pt-3">
            <MetaLabel className="text-[0.65rem] text-text-muted">Evidence</MetaLabel>
            <EvidenceList evidence={component.evidence} />
          </div>
        </div>
      ) : null}
    </FadeInNewData>
  );
}

export function SystemMapExplorer() {
  const [selectedId, setSelectedId] = useState<string>(ARCHITECTURE_COMPONENTS[0].id);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const reducedMotion = useReducedMotionSafe();

  const selectedComponent =
    ARCHITECTURE_COMPONENTS.find((c) => c.id === selectedId) ?? ARCHITECTURE_COMPONENTS[0];

  /** Which flow steps touch each component, by 1-based step number. */
  const stepNumbersByComponent = useMemo(() => {
    const map = new Map<string, number[]>();
    ARCHITECTURE_FLOW.forEach((step, index) => {
      for (const componentId of step.componentIds) {
        const list = map.get(componentId) ?? [];
        list.push(index + 1);
        map.set(componentId, list);
      }
    });
    return map;
  }, []);

  const activeStep = useMemo(
    () => ARCHITECTURE_FLOW.find((step) => step.componentIds.includes(selectedId)) ?? null,
    [selectedId],
  );

  const connectors = useConnectors(containerRef, activeStep);

  const selectedStepLabels = (stepNumbersByComponent.get(selectedComponent.id) ?? []).map(
    (n) => `${String(n).padStart(2, "0")} ${ARCHITECTURE_FLOW[n - 1].label}`,
  );

  return (
    <div className="flex flex-col gap-10">
      <div className="flex flex-col gap-3">
        <MetaLabel>System map</MetaLabel>
        <Body className="max-w-2xl text-sm">
          An operational alert enters at the left and becomes an evidence-grounded hypothesis and a human decision. The
          numbered spine is the real path a live investigation takes; the framed rows are the seven layers it passes
          through. Select any step or component to inspect the real implementation behind it.
        </Body>
        <p className="sr-only">
          This is a system map. An alert enters at layer one, entry and orchestration, and becomes a human decision by
          layer five, human control. Layer six, grounding and safety, and layer seven, memory, run alongside the
          investigation graph rather than after it. Each of the ten numbered flow steps below lists the components it
          uses.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1fr)_360px] lg:items-start">
        <div ref={containerRef} className="relative grid grid-cols-1 gap-8 lg:grid-cols-[240px_minmax(0,1fr)]">
          {!reducedMotion && connectors.length > 0 ? (
            <svg
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 z-20 hidden h-full w-full text-text-secondary lg:block"
              preserveAspectRatio="none"
            >
              {connectors.map((connector) => (
                <path
                  key={connector.id}
                  d={connector.d}
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1}
                  strokeDasharray="3 3"
                />
              ))}
            </svg>
          ) : null}

          <div className="relative z-10 flex flex-col gap-2">
            <MetaLabel className="text-[0.65rem] text-text-muted">Investigation flow</MetaLabel>
            <FlowSpine steps={ARCHITECTURE_FLOW} selectedComponentId={selectedId} onSelectStep={(step) => setSelectedId(step.componentIds[0])} />
          </div>

          <div className="relative z-10 flex flex-col gap-4">
            {ARCHITECTURE_SECTIONS.map((section) => {
              const components = ARCHITECTURE_COMPONENTS.filter((c) => c.section === section.id);
              return (
                <LayerRow key={section.id} title={section.title} framing={section.storyFraming}>
                  {components.map((component) => (
                    <ComponentNode
                      key={component.id}
                      component={component}
                      isSelected={component.id === selectedId}
                      onSelect={() => setSelectedId(component.id)}
                    />
                  ))}
                </LayerRow>
              );
            })}
          </div>
        </div>

        <div className="lg:sticky lg:top-20">
          <DetailPanel component={selectedComponent} stepLabels={selectedStepLabels} />
        </div>
      </div>

      <FutureWork />
    </div>
  );
}

function FutureWork() {
  return (
    <section className="flex flex-col gap-4 border-t border-rule-standard pt-8">
      <div className="flex flex-col gap-1">
        <MetaLabel className="text-[0.65rem] text-text-muted">Future work: not implemented</MetaLabel>
        <Body className="max-w-2xl text-sm">
          These do not exist in ARGUS today. They are listed here so the boundary between what is real and what is planned stays
          explicit, never implied by omission.
        </Body>
      </div>
      <ul className="grid grid-cols-1 gap-x-8 gap-y-4 border-t border-rule-standard sm:grid-cols-2">
        {ARCHITECTURE_FUTURE_WORK.map((item) => (
          <li key={item.id} className="flex flex-col gap-1.5 border-b border-rule-quiet py-4">
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-medium text-text-primary">{item.label}</span>
              <span className="font-mono text-[0.6rem] uppercase tracking-wide text-semantic-unavailable">Not implemented</span>
            </div>
            <Caption className="text-xs">{item.description}</Caption>
            <Caption className="text-xs italic">{item.reason}</Caption>
          </li>
        ))}
      </ul>
    </section>
  );
}
