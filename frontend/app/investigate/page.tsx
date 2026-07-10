import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { PageHeader } from "@/components/shell/page-header";
import { EmptyState } from "@/components/primitives/states";
import { Compass } from "lucide-react";

export const metadata: Metadata = { title: "Investigate" };

export default function InvestigatePage() {
  return (
    <PageContainer size="prose">
      <PageHeader
        eyebrow="Live investigation"
        title="Start an investigation"
        description="Submit a real operational alert and watch ARGUS gather evidence, form a hypothesis, and decide whether to act -- live, with every step inspectable."
      />
      <div className="pb-20">
        <EmptyState
          icon={<Compass className="size-6" />}
          title="Investigation submission is not yet connected"
          description="This page will host the live alert form and streamed investigation experience next."
        />
      </div>
    </PageContainer>
  );
}
