import { CardTitle, Body, IdentifierLabel, MetaLabel } from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { UnavailableState } from "@/components/status/unavailable-state";
import { MetricValue } from "@/components/status/metric-value";
import { describeAggregateStructuralStatus } from "@/lib/investigation/grounding-presentation";
import type { ConfidencePresentation, HypothesisPresentation, Maybe } from "@/lib/investigation/projection-types";

/** One aggregate grounding row -- concise headline first, the verbatim
 * backend status string kept for Engineering mode. Shares the Evidence
 * Graph's grounding vocabulary via `describeAggregateStructuralStatus`. */
function GroundingRow({ label, raw, isEngineering }: { label: string; raw: string | null; isEngineering: boolean }) {
  const presentation = describeAggregateStructuralStatus(raw);
  if (!presentation) return null;
  return (
    <div className="flex flex-col gap-0.5">
      <MetaLabel>{label}</MetaLabel>
      <StatusBadge status={presentation.role} label={presentation.headline} />
      {isEngineering ? <IdentifierLabel className="block break-words">{presentation.sourceText}</IdentifierLabel> : null}
    </div>
  );
}

export function ReasoningPanel({
  hypothesis,
  confidence,
  isEngineering = false,
  className,
}: {
  hypothesis: Maybe<HypothesisPresentation>;
  confidence: Maybe<ConfidencePresentation>;
  isEngineering?: boolean;
  className?: string;
}) {
  return (
    <div className={className}>
      <CardTitle className="mb-3">Hypothesis</CardTitle>
      {hypothesis.available ? (
        <div className="flex flex-col gap-3">
          <Body>{hypothesis.value.excerpt || "(empty)"}</Body>
          {hypothesis.value.structuredCausalStatus || hypothesis.value.structuredCausalStatusV3 ? (
            <div className="flex flex-col gap-2">
              <GroundingRow label="Structural grounding · V2" raw={hypothesis.value.structuredCausalStatus} isEngineering={isEngineering} />
              <GroundingRow label="Structural grounding · V3 fields" raw={hypothesis.value.structuredCausalStatusV3} isEngineering={isEngineering} />
            </div>
          ) : null}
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
