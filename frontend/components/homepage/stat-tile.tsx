import { MetaLabel, Caption } from "@/components/primitives/typography";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { HeadlineMetric } from "@/lib/homepage/metrics";

/** No stat-tile primitive existed before M10.3 -- this is the one new small
 * presentational component, composed from existing typography + tooltip
 * primitives rather than inventing new color/status logic. */
export function StatTile({ metric, showSource }: { metric: HeadlineMetric; showSource: boolean }) {
  return (
    <div className="flex flex-col gap-2 rounded-lg border border-border-subtle bg-surface p-5">
      <span className="font-mono text-4xl font-semibold tracking-tight text-text-primary">{metric.value}</span>
      <MetaLabel className="text-text-secondary">{metric.label}</MetaLabel>
      <Caption>{metric.caption}</Caption>
      {showSource ? (
        <Tooltip>
          <TooltipTrigger className="w-fit font-mono text-[0.65rem] text-text-muted underline decoration-dotted underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
            source
          </TooltipTrigger>
          <TooltipContent>{metric.sourceNote}</TooltipContent>
        </Tooltip>
      ) : null}
    </div>
  );
}
