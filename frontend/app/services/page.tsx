import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { ServicesDirectory } from "@/components/workspace/services-view";
import { WorkspaceHeader } from "@/components/workspace/workspace-subnav";

export const metadata: Metadata = { title: "Services" };

export default function ServicesPage() {
  return (
    <PageContainer size="wide">
      <WorkspaceHeader
        title="Services"
        description="Every service ARGUS has investigated, and how often its accepted claims named each one as a root cause or a symptom."
      />
      <div className="pt-6 pb-20">
        <ServicesDirectory />
      </div>
    </PageContainer>
  );
}
