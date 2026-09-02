import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { PageHeader } from "@/components/shell/page-header";
import { PreInvestigationContext } from "@/components/theater/pre-investigation-context";
import { StartInvestigationForm } from "@/components/theater/start-investigation-form";

export const metadata: Metadata = { title: "Investigate" };

export default function InvestigatePage() {
  return (
    <PageContainer size="prose">
      <PageHeader
        eyebrow="Live investigation"
        title="Start an investigation"
        description="Submit a real operational alert and watch ARGUS gather evidence, form a hypothesis, and decide whether to act live, with every step inspectable."
      />
      <div className="flex flex-col gap-10 pb-20">
        <PreInvestigationContext />
        <StartInvestigationForm />
      </div>
    </PageContainer>
  );
}
