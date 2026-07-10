import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { Section } from "@/components/shell/section";
import { Display, Body, MetaLabel } from "@/components/primitives/typography";

export const metadata: Metadata = { title: "Engineering" };

const THREADS = [
  { name: "Journey", detail: "The milestone-by-milestone build, in order, including the dead ends." },
  { name: "Decisions", detail: "Why ARGUS is built the way it is -- the tradeoffs, not just the outcomes." },
  { name: "Limitations", detail: "What ARGUS honestly cannot do yet, and why." },
];

export default function EngineeringPage() {
  return (
    <PageContainer size="prose">
      <Section className="items-start text-left">
        <MetaLabel>How this was built</MetaLabel>
        <Display as="h1" className="text-headline">
          Engineering, without
          <br />
          the highlight reel.
        </Display>
        <Body className="max-w-xl text-base">
          ARGUS was built in public, one narrow milestone at a time -- including the diagnostic
          misses, the schema ambiguities, and the corrections. This is where that record will
          live.
        </Body>
      </Section>
      <Section className="grid grid-cols-1 gap-8 py-0 pb-20 sm:grid-cols-3">
        {THREADS.map((thread) => (
          <div key={thread.name} className="flex flex-col gap-2">
            <p className="text-sm font-medium text-text-primary">{thread.name}</p>
            <p className="text-sm text-text-muted">{thread.detail}</p>
          </div>
        ))}
      </Section>
    </PageContainer>
  );
}
