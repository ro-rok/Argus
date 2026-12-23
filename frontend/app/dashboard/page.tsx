import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { WorkspaceHeader } from "@/components/workspace/workspace-subnav";
import { DashboardView } from "@/components/workspace/dashboard-view";

export const metadata: Metadata = { title: "Dashboard" };

export default function DashboardPage() {
  return (
    <PageContainer size="wide">
      <WorkspaceHeader
        title="Dashboard"
        description="What needs a decision, what is still running, and how the accepted investigations held up against ground truth."
      />
      <div className="pt-6">
        <DashboardView />
      </div>
    </PageContainer>
  );
}
