"use client";

import { useState } from "react";
import { CardTitle, MetaLabel, Body, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { FadeInNewData } from "@/components/motion/primitives";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { cn } from "@/lib/utils";
import {
  ARCHITECTURE_COMPONENTS,
  ARCHITECTURE_FLOW,
  ARCHITECTURE_FUTURE_WORK,
  ARCHITECTURE_SECTIONS,
  type ArchitectureComponent,
} from "@/lib/architecture/system-map";

/**
 * M10.6 Phase A: the real, bounded systems map, not a generic React Flow
 * canvas. A reviewer picks a flow step or a component (real <button>
 * elements, natively keyboard-reachable and activatable) and reads its
 * detail in one shared panel. Story and Engineering mode read the exact
 * same `ArchitectureComponent` record; Engineering mode reveals the
 * implementation path, contract, and evidence, Story mode does not.
 */

function FlowRail({ selectedId, onSelect }: { selectedId: string; onSelect: (componentId: string) => void }) {
  return (
    <ol className="flex flex-col gap-0 border-t border-border-subtle">
      {ARCHITECTURE_FLOW.map((step, index) => {
        const isActive = step.componentIds.includes(selectedId);
        return (
          <li key={step.id} className="border-b border-border-subtle">
            <button
              type="button"
              aria-pressed={isActive}
              onClick={() => onSelect(step.componentIds[0])}
              className={cn(
                "flex w-full items-start gap-4 px-1 py-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
                isActive ? "bg-bg-elevated" : "hover:bg-bg-elevated/60",
              )}
            >
              <span className="mt-0.5 shrink-0 font-mono text-xs text-text-muted">{String(index + 1).padStart(2, "0")}</span>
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

function ComponentButton({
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
      aria-pressed={isSelected}
      onClick={onSelect}
      className={cn(
        "flex flex-col gap-1 rounded-lg border p-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
        isSelected
          ? "border-semantic-observation/50 bg-semantic-observation/10"
          : "border-border-subtle bg-surface hover:border-border-default",
      )}
    >
      <span className="text-sm font-medium text-text-primary">{component.label}</span>
      <span className="text-xs leading-normal text-text-muted">{component.storySummary}</span>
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

function DetailPanel({ component }: { component: ArchitectureComponent }) {
  const { isEngineering } = usePresentationMode();
  const section = ARCHITECTURE_SECTIONS.find((s) => s.id === component.section);

  return (
    <FadeInNewData motionKey={component.id} className="flex flex-col gap-5 rounded-lg border border-border-subtle bg-surface p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col gap-1">
          {section ? <MetaLabel className="text-[0.65rem] text-text-muted">{section.title}</MetaLabel> : null}
          <CardTitle>{component.label}</CardTitle>
        </div>
        <StatusBadge status="observed" label="Implemented" />
      </div>

      <Body className="text-sm">{component.storySummary}</Body>

      {isEngineering ? (
        <div className="flex flex-col gap-4 border-t border-border-subtle pt-4">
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
            <div className="flex flex-col gap-0.5 rounded-md border border-semantic-insufficient/40 bg-semantic-insufficient/10 p-3">
              <MetaLabel className="text-[0.65rem] text-semantic-insufficient">Known limitation</MetaLabel>
              <Caption className="text-xs text-text-secondary">{component.knownLimitation}</Caption>
            </div>
          ) : null}
          <div className="flex flex-col gap-1.5 border-t border-border-subtle pt-3">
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
  const selectedComponent = ARCHITECTURE_COMPONENTS.find((c) => c.id === selectedId) ?? ARCHITECTURE_COMPONENTS[0];

  return (
    <div className="flex flex-col gap-10">
      <div className="flex flex-col gap-3">
        <MetaLabel>Investigation flow</MetaLabel>
        <Body className="max-w-2xl text-sm">
          Select any step to see the real component behind it. This is the actual path a live investigation takes, not a simplified
          summary of it.
        </Body>
        <FlowRail selectedId={selectedId} onSelect={setSelectedId} />
      </div>

      <div className="grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1fr)_380px] lg:items-start">
        <div className="flex flex-col gap-8">
          {ARCHITECTURE_SECTIONS.map((section) => {
            const components = ARCHITECTURE_COMPONENTS.filter((c) => c.section === section.id);
            return (
              <section key={section.id} className="flex flex-col gap-3">
                <div className="flex flex-col gap-1">
                  <MetaLabel className="text-[0.65rem] text-text-muted">{section.title}</MetaLabel>
                  <Body className="text-sm">{section.storyFraming}</Body>
                </div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {components.map((component) => (
                    <ComponentButton
                      key={component.id}
                      component={component}
                      isSelected={component.id === selectedId}
                      onSelect={() => setSelectedId(component.id)}
                    />
                  ))}
                </div>
              </section>
            );
          })}
        </div>

        <div className="lg:sticky lg:top-20">
          <DetailPanel component={selectedComponent} />
        </div>
      </div>

      <FutureWork />
    </div>
  );
}

function FutureWork() {
  return (
    <section className="flex flex-col gap-4 border-t border-border-subtle pt-8">
      <div className="flex flex-col gap-1">
        <MetaLabel className="text-[0.65rem] text-text-muted">Future work: not implemented</MetaLabel>
        <Body className="max-w-2xl text-sm">
          These do not exist in ARGUS today. They are listed here so the boundary between what is real and what is planned stays
          explicit, never implied by omission.
        </Body>
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {ARCHITECTURE_FUTURE_WORK.map((item) => (
          <div key={item.id} className="flex flex-col gap-1.5 rounded-lg border border-dashed border-border-subtle p-3">
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-medium text-text-primary">{item.label}</span>
              <StatusBadge status="unavailable" label="Not implemented" />
            </div>
            <Caption className="text-xs">{item.description}</Caption>
            <Caption className="text-xs italic">{item.reason}</Caption>
          </div>
        ))}
      </div>
    </section>
  );
}
