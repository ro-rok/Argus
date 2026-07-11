import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { PageHeader } from "@/components/shell/page-header";
import { JourneyExplorer } from "@/components/engineering/journey-explorer";

export const metadata: Metadata = { title: "Engineering" };

export default function EngineeringPage() {
  return (
    <PageContainer size="wide">
      <PageHeader
        eyebrow="How this was built"
        title="Engineering"
        description="ARGUS was built one narrow milestone at a time, including the diagnostic misses, the schema ambiguities, and the corrections. Every stage below ends with something that became measurable afterward, not just a description of what changed."
      />
      <div className="pb-24">
        <JourneyExplorer />
      </div>
    </PageContainer>
  );
}
