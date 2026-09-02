"use client";

import { useState } from "react";
import Link from "next/link";
import { useMultiScenarioComparison } from "@/lib/hooks/use-showcase-comparisons";
import { buildFaultClassPreview, type FaultClassPreview } from "@/lib/homepage/fault-classes";
import { CardTitle, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { Button } from "@/components/ui/button";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { FadeInNewData } from "@/components/motion/primitives";
import { cn } from "@/lib/utils";

/** A small, honest service-relationship glyph per fault class. No fake
 * telemetry -- resource-pressure shows no CPU%, since the real testbed has
 * no CPU-utilization metric (docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md #13). */
function FaultGlyph({ faultClass }: { faultClass: string }) {
  if (faultClass === "hard_dependency_outage") {
    return (
      <p className="font-mono text-sm text-text-secondary">
        checkout-service <span className="text-semantic-failed">──✕──▶</span> payment-service
      </p>
    );
  }
  if (faultClass === "downstream_latency_timeout_degradation") {
    return (
      <p className="font-mono text-sm text-text-secondary">
        checkout-service <span className="text-semantic-insufficient">──∿∿──▶</span> payment-service
      </p>
    );
  }
  return <p className="font-mono text-sm text-text-secondary">product-catalog-service under bounded CPU pressure</p>;
}

export function FaultClassSection() {
  const comparisonQuery = useMultiScenarioComparison();
  const [activeFaultClass, setActiveFaultClass] = useState<string | null>(null);

  if (comparisonQuery.isLoading) {
    return <LoadingState label="Loading fault classes" />;
  }
  if (!comparisonQuery.data) {
    return <ErrorState description="The multi-scenario fault-class comparison could not be loaded right now." />;
  }

  const faultClasses: FaultClassPreview[] = buildFaultClassPreview(comparisonQuery.data);
  const active = faultClasses.find((entry) => entry.faultClass === activeFaultClass) ?? faultClasses[0];

  return (
    <div className="flex flex-col gap-6">
      <div className="grid gap-4 sm:grid-cols-3">
        {faultClasses.map((entry) => (
          <button
            key={entry.faultClass}
            type="button"
            onMouseEnter={() => setActiveFaultClass(entry.faultClass)}
            onFocus={() => setActiveFaultClass(entry.faultClass)}
            onClick={() => setActiveFaultClass(entry.faultClass)}
            aria-pressed={active?.faultClass === entry.faultClass}
            className={cn(
              "flex flex-col items-start gap-2 border p-4 text-left transition-colors duration-[var(--motion-control)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
              active?.faultClass === entry.faultClass
                ? "border-rule-emphasized bg-surface-selected"
                : "border-rule-quiet bg-surface-field hover:border-rule-standard",
            )}
          >
            <CardTitle>{entry.faultClassLabel}</CardTitle>
            <IdentifierLabel>{entry.incidentId}</IdentifierLabel>
          </button>
        ))}
      </div>

      {active ? (
        <FadeInNewData motionKey={active.faultClass} className="border border-rule-standard bg-surface-annotation p-5">
          <FaultGlyph faultClass={active.faultClass} />
          <Caption className="mt-2">Root cause: {active.rootCauseComponent}</Caption>
        </FadeInNewData>
      ) : null}

      <div>
        <Button size="sm" variant="outline" nativeButton={false} render={<Link href="/incidents" />}>
          Explore incidents
        </Button>
      </div>
    </div>
  );
}
