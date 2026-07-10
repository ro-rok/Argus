import { CardTitle, Body } from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { UnavailableState } from "@/components/status/unavailable-state";
import { MetricValue } from "@/components/status/metric-value";
import type { ConfidencePresentation, HypothesisPresentation, Maybe } from "@/lib/investigation/projection-types";

export function ReasoningPanel({
  hypothesis,
  confidence,
  className,
}: {
  hypothesis: Maybe<HypothesisPresentation>;
  confidence: Maybe<ConfidencePresentation>;
  className?: string;
}) {
  return (
    <div className={className}>
      <CardTitle className="mb-3">Hypothesis</CardTitle>
      {hypothesis.available ? (
        <div className="flex flex-col gap-2">
          <Body>{hypothesis.value.excerpt || "(empty)"}</Body>
          <div className="flex flex-wrap gap-2">
            {hypothesis.value.structuredCausalStatus ? <StatusBadge status={hypothesis.value.structuredCausalStatus} label={`V2: ${hypothesis.value.structuredCausalStatus}`} /> : null}
            {hypothesis.value.structuredCausalStatusV3 ? <StatusBadge status={hypothesis.value.structuredCausalStatusV3} label={`V3: ${hypothesis.value.structuredCausalStatusV3}`} /> : null}
          </div>
        </div>
      ) : (
        <UnavailableState reason={hypothesis.reason} />
      )}

      <CardTitle className="mb-3 mt-6">Confidence</CardTitle>
      {confidence.available ? (
        <MetricValue value={Math.round(confidence.value.value * 100)} unit="%" />
      ) : (
        <UnavailableState reason={confidence.reason} variant="inline" />
      )}
    </div>
  );
}
