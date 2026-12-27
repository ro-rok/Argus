import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { ExperimentWorkspace } from "@/components/experiments/experiment-workspace";

export const metadata: Metadata = { title: "Experiment" };

export default async function ExperimentPage({ params }: { params: Promise<{ experimentId: string }> }) {
  const { experimentId } = await params;
  return (
    <PageContainer size="wide">
      <div className="py-10 sm:py-14">
        <ExperimentWorkspace experimentId={experimentId} />
      </div>
    </PageContainer>
  );
}
