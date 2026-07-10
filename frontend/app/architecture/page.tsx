import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { Section } from "@/components/shell/section";
import { Display, Body, MetaLabel } from "@/components/primitives/typography";

export const metadata: Metadata = { title: "Architecture" };

export default function ArchitecturePage() {
  return (
    <PageContainer size="prose">
      <Section className="items-start text-left">
        <MetaLabel>System design</MetaLabel>
        <Display as="h1" className="text-headline">
          One investigation system.
          <br />
          Every layer traceable.
        </Display>
        <Body className="max-w-xl text-base">
          From alert ingestion through hybrid retrieval, the LangGraph investigation loop,
          structured causal reasoning, and durable event streaming -- an interactive walkthrough
          of how ARGUS is actually built is arriving here.
        </Body>
      </Section>
    </PageContainer>
  );
}
