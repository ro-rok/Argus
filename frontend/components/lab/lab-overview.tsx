import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { Display, MetaLabel, CardTitle, Body, Caption } from "@/components/primitives/typography";
import { FadeInNewData } from "@/components/motion/primitives";
import type { LabTab } from "@/lib/hooks/use-lab-tab";

/**
 * M10.5.1: the Lab's editorial entry surface -- shown at `/lab` with no
 * `tab` param, before the five-tab technical shell. An entry point, not a
 * sixth tab: it renders no `role="tablist"`/`role="tab"` semantics at all,
 * and every card is a plain link into the existing `?tab=` contract
 * (`lib/hooks/use-lab-tab.ts`), never a new routing mechanism.
 */

interface OverviewCard {
  tab: LabTab;
  label: string;
  question: string;
  purpose: string;
}

const OVERVIEW_CARDS: OverviewCard[] = [
  {
    tab: "grounding",
    label: "Grounding",
    question: "When is a citation actually evidence?",
    purpose: "Inspect the difference between structural citation validity, semantic support, and causal correctness.",
  },
  {
    tab: "models",
    label: "Models",
    question: "Same evidence. Different behavior.",
    purpose: "Compare how production, experimental, and shadow models behave against the same bounded evidence.",
  },
  {
    tab: "retrieval",
    label: "Retrieval",
    question: "Why hybrid retrieval survived evaluation.",
    purpose: "Inspect lexical, semantic, and hybrid retrieval behavior without collapsing different experiments into one score.",
  },
  {
    tab: "evaluation",
    label: "Evaluation",
    question: "How ARGUS measures correctness.",
    purpose: "Inspect exact root-cause correctness, category accuracy, retrieval performance, calibration, and semantic grounding separately.",
  },
  {
    tab: "failure-analysis",
    label: "Failure Analysis",
    question: "When plausible context becomes the wrong answer.",
    purpose: "Trace how missing observability, plausible retrieved context, and structurally valid citations produced the wrong mechanism in REAL-INC-005.",
  },
];

export function LabOverview() {
  return (
    <div className="flex flex-col gap-8 pb-24">
      <div className="argus-page-header flex flex-col gap-5 border-b border-rule-standard py-10 sm:py-14">
        <MetaLabel>ARGUS Lab</MetaLabel>
        <Display as="h1" className="max-w-2xl">
          Inspect the experiments, failures, and evaluations that shaped the investigation system.
        </Display>
        <Caption className="max-w-2xl">
          A controlled evaluation workbench. Every figure inside is read from a frozen, accepted artifact; where the data does
          not exist, that is shown as unavailable rather than filled in. Open an instrument to begin.
        </Caption>
      </div>

      <FadeInNewData motionKey="lab-overview">
        <div className="flex flex-col divide-y divide-rule-standard border-y border-rule-standard">
          {OVERVIEW_CARDS.map((card) => (
            <Link
              key={card.tab}
              href={`/lab?tab=${card.tab}`}
              className="group flex flex-col gap-3 py-8 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring sm:flex-row sm:items-start sm:justify-between sm:gap-8 sm:py-10"
            >
              <div className="flex flex-col gap-2 sm:max-w-xl">
                <MetaLabel className="text-[0.65rem] text-text-muted">{card.label}</MetaLabel>
                <CardTitle as="h2" className="text-2xl sm:text-3xl">
                  {card.question}
                </CardTitle>
                <Body className="text-sm">{card.purpose}</Body>
              </div>
              <span className="mt-1 inline-flex shrink-0 items-center gap-1.5 font-mono text-xs uppercase tracking-wide text-text-secondary transition-colors group-hover:text-text-primary">
                Open
                <ArrowRight className="size-3" aria-hidden="true" />
              </span>
            </Link>
          ))}
        </div>
      </FadeInNewData>
    </div>
  );
}
