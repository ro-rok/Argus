import { ARCHITECTURE_TEASER_NODES } from "@/lib/homepage/architecture-teaser";
import { OBSERVATION_SOURCE_IDS } from "@/lib/homepage/causal-claim";
import { MetaLabel, Caption } from "@/components/primitives/typography";
import { cn } from "@/lib/utils";

/**
 * Chapter 02. The four operational sources an investigation reads from,
 * taken from the architecture teaser's own real/simulated classification so
 * there is exactly one place in the codebase that decides which parts of
 * ARGUS are real.
 *
 * The simulated one is not hidden or softened. A page about evidence that
 * quietly rounded "simulated" up to "real" would be arguing against itself.
 */
export function EvidenceSourcesSection() {
  const sources = OBSERVATION_SOURCE_IDS.map((id) =>
    ARCHITECTURE_TEASER_NODES.find((node) => node.id === id),
  ).filter((node): node is NonNullable<typeof node> => Boolean(node));

  return (
    <ol className="grid gap-px border-y border-rule-standard bg-rule-quiet sm:grid-cols-2">
      {sources.map((source, index) => (
        <li key={source.id} className="flex flex-col bg-bg-base p-6 sm:p-8">
          <div className="flex items-baseline justify-between gap-4">
            <span className="font-mono text-annotation tabular-nums text-text-muted">
              {String(index + 1).padStart(2, "0")}
            </span>
            <span
              className={cn(
                "font-mono text-annotation uppercase tracking-[0.14em]",
                source.status === "real" ? "text-semantic-observation" : "text-semantic-unavailable",
              )}
            >
              {source.status === "real" ? "real source" : "simulated"}
            </span>
          </div>
          <MetaLabel as="p" className="mt-4 text-base font-medium normal-case tracking-normal text-text-primary">
            {source.label}
          </MetaLabel>
          <Caption className="mt-2">{source.description}</Caption>
        </li>
      ))}
    </ol>
  );
}
