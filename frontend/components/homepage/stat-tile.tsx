import { MetaLabel, Caption } from "@/components/primitives/typography";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { HeadlineMetric } from "@/lib/homepage/metrics";

/**
 * One headline figure, composed as an editorial measurement rather than a
 * card: an oversized mono value sitting on a hairline, its label beneath.
 * The value is the only thing in chapter 08 allowed to be this large --
 * that is what makes the four of them read as the record's summary line.
 */
export function StatTile({ metric, showSource }: { metric: HeadlineMetric; showSource: boolean }) {
  return (
    <div className="flex flex-col border-t border-rule-emphasized pt-5">
      <span className="font-mono text-[clamp(2.25rem,5vw,3.25rem)] font-medium leading-none tracking-tight tabular-nums text-text-primary">
        {metric.value}
      </span>
      <MetaLabel className="mt-4 text-text-secondary">{metric.label}</MetaLabel>
      <Caption className="mt-2">{metric.caption}</Caption>
      {showSource ? (
        <Tooltip>
          <TooltipTrigger className="mt-3 w-fit font-mono text-annotation text-text-muted underline decoration-dotted underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
            source
          </TooltipTrigger>
          <TooltipContent>{metric.sourceNote}</TooltipContent>
        </Tooltip>
      ) : null}
    </div>
  );
}
