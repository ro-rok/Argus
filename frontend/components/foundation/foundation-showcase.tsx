"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import {
  Display,
  Headline,
  PageTitle,
  CardTitle,
  Body,
  Caption,
  MetaLabel,
  IdentifierLabel,
} from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { SemanticDot } from "@/components/status/semantic-dot";
import { MetadataLabel } from "@/components/status/metadata-label";
import { MetricValue } from "@/components/status/metric-value";
import { EmptyValue } from "@/components/status/empty-value";
import { EvidenceCard } from "@/components/evidence/evidence-card";
import { LoadingState, EmptyState, ErrorState, BackendUnavailableState, HistoricalUnavailableState } from "@/components/primitives/states";
import { BackendHealthBadge } from "@/components/shell/backend-health-badge";
import { ModeToggle } from "@/components/navigation/mode-toggle";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { SEMANTIC_ROLES, STATUS_VOCABULARY } from "@/lib/design/semantics";
import { FadeInNewData, RevealMetadata } from "@/components/motion/primitives";

function ShowcaseSection({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-4 py-10">
      <CardTitle className="text-lg">{title}</CardTitle>
      {children}
    </section>
  );
}

export function FoundationShowcase() {
  const { mode } = usePresentationMode();
  const [motionTrigger, setMotionTrigger] = useState(0);

  return (
    <div className="flex flex-col divide-y divide-border-subtle">
      <ShowcaseSection title="Typography">
        <div className="flex flex-col gap-4">
          <Display>Display hero</Display>
          <Headline>Section headline</Headline>
          <PageTitle>Page title</PageTitle>
          <CardTitle>Card title</CardTitle>
          <Body>Body copy sets the narrative tone outside the investigation surface.</Body>
          <Caption>Caption text supports body copy without competing for attention.</Caption>
          <MetaLabel>REAL-INC-005 · FAILURE ANALYSIS</MetaLabel>
          <IdentifierLabel>incident:INC-example:tool:query_metrics:obs-2</IdentifierLabel>
        </div>
      </ShowcaseSection>

      <ShowcaseSection title="Semantic colors (Visual Law 4)">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {SEMANTIC_ROLES.map((role) => (
            <div key={role} className="flex items-center gap-2 rounded-md border border-border-subtle p-3">
              <SemanticDot role={role} aria-label={role} />
              <span className="font-mono text-xs capitalize text-text-secondary">{role}</span>
            </div>
          ))}
        </div>
      </ShowcaseSection>

      <ShowcaseSection title="Story / Engineering mode">
        <div className="flex items-center gap-4">
          <ModeToggle />
          <Caption>Current mode: {mode}</Caption>
        </div>
      </ShowcaseSection>

      <ShowcaseSection title="Status badges">
        <div className="flex flex-wrap gap-2">
          {STATUS_VOCABULARY.map((status) => (
            <StatusBadge key={status} status={status} />
          ))}
          <StatusBadge status="totally_unknown_status" label="totally_unknown_status" />
        </div>
      </ShowcaseSection>

      <ShowcaseSection title="Metadata + metric values">
        <div className="flex max-w-sm flex-col gap-2 rounded-md border border-border-subtle p-4">
          <MetadataLabel label="window" value="30 min" />
          <MetadataLabel label="provider" value="prometheus" />
          <MetadataLabel label="latency" value={<MetricValue value={1358} unit="ms" />} />
          <MetadataLabel
            label="cache hit rate"
            value={<MetricValue value={null} unavailableReason="Provider does not support metric semantic" />}
          />
          <MetadataLabel label="optional field" value={<EmptyValue />} />
        </div>
      </ShowcaseSection>

      <ShowcaseSection title="Evidence cards">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <EvidenceCard
            kind="tool_observation"
            evidenceId="OBS-05"
            toolName="query_metrics"
            subject="payment-service · latency"
            status="observed"
            value={1358}
            unit="ms"
            metadata={[
              { label: "window", value: "30 min" },
              { label: "provider", value: "prometheus" },
            ]}
          />
          <EvidenceCard
            kind="retrieved_context"
            evidenceId="DOC-03"
            title="Payment Dependency Timeout Handling"
            description="checkout-service → payment-service · synchronous critical path"
            status="retrieved"
            metadata={[
              { label: "hybrid rank", value: "#1" },
              { label: "trust", value: "Runbook" },
            ]}
          />
          <EvidenceCard
            kind="tool_observation"
            evidenceId="OBS-02"
            toolName="query_metrics"
            subject="cache hit rate"
            status="insufficient"
            value={null}
            unavailableReason="Provider does not support metric semantic"
          />
        </div>
      </ShowcaseSection>

      <ShowcaseSection title="Loading / empty / error / unavailable states">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <LoadingState label="Loading evidence" />
          <EmptyState title="No evidence yet" description="Nothing has been gathered for this incident." />
          <ErrorState description="The request could not be completed. Try again in a moment." />
          <BackendUnavailableState />
          <HistoricalUnavailableState />
        </div>
      </ShowcaseSection>

      <ShowcaseSection title="Backend health">
        <BackendHealthBadge />
      </ShowcaseSection>

      <ShowcaseSection title="Buttons">
        <div className="flex flex-wrap items-center gap-3">
          <Button>Default</Button>
          <Button variant="outline">Outline</Button>
          <Button variant="ghost">Ghost</Button>
          <Button variant="destructive">Destructive</Button>
          <Button size="sm">Small</Button>
          <Button size="lg">Large</Button>
        </div>
      </ShowcaseSection>

      <ShowcaseSection title="Command palette">
        <Caption>
          Press <kbd className="rounded border border-border-subtle bg-bg-elevated px-1.5 py-0.5 font-mono text-xs">⌘K</kbd>{" "}
          (or Ctrl+K) anywhere to open the global command palette.
        </Caption>
      </ShowcaseSection>

      <ShowcaseSection title="Motion primitives (Visual Law 3 -- state change only)">
        <div className="flex flex-col gap-4">
          <Button variant="outline" onClick={() => setMotionTrigger((n) => n + 1)}>
            Simulate new data arriving
          </Button>
          <div className="flex flex-wrap gap-6">
            <FadeInNewData motionKey={motionTrigger} className="rounded-md border border-border-subtle p-3 text-sm">
              fadeInNewData (trigger #{motionTrigger})
            </FadeInNewData>
            <RevealMetadata motionKey={motionTrigger} className="rounded-md border border-border-subtle p-3 text-sm">
              revealMetadata (trigger #{motionTrigger})
            </RevealMetadata>
            <StatusBadge key={motionTrigger} status={motionTrigger % 2 === 0 ? "observed" : "supported"} />
          </div>
        </div>
      </ShowcaseSection>
      <Separator />
    </div>
  );
}
