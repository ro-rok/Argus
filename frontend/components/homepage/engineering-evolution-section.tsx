"use client";

import Link from "next/link";
import { useEngineeringEvolution } from "@/lib/hooks/use-showcase-comparisons";
import { buildEngineeringEvolution } from "@/lib/homepage/engineering-evolution";
import { CardTitle, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { Button } from "@/components/ui/button";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { SemanticDot } from "@/components/status/semantic-dot";

export function EngineeringEvolutionSection() {
  const evolutionQuery = useEngineeringEvolution();

  if (evolutionQuery.isLoading) {
    return <LoadingState label="Loading engineering evolution" />;
  }
  if (!evolutionQuery.data) {
    return <ErrorState description="The REAL-INC-001 -> 002 -> 003 engineering evolution comparison could not be loaded right now." />;
  }

  const steps = buildEngineeringEvolution(evolutionQuery.data);

  return (
    <div className="flex flex-col gap-6">
      <ol className="flex flex-col gap-4 sm:flex-row sm:gap-6">
        {steps.map((step, index) => (
          <li key={step.incidentId} className="flex flex-1 flex-col gap-2 rounded-lg border border-border-subtle bg-surface p-4">
            <div className="flex items-center gap-2">
              <SemanticDot role={step.overallPass ? "supported" : "insufficient"} />
              <IdentifierLabel className="text-sm">{step.incidentId}</IdentifierLabel>
            </div>
            <CardTitle>{step.headline}</CardTitle>
            <Caption>{step.detail}</Caption>
            {index < steps.length - 1 ? <span className="text-text-muted" aria-hidden="true">→</span> : null}
          </li>
        ))}
      </ol>
      <div>
        <Button size="sm" variant="outline" nativeButton={false} render={<Link href="/engineering" />}>
          See the engineering journey
        </Button>
      </div>
    </div>
  );
}
