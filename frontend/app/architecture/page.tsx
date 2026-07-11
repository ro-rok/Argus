import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { PageHeader } from "@/components/shell/page-header";
import { SystemMapExplorer } from "@/components/architecture/system-map-explorer";

export const metadata: Metadata = { title: "Architecture" };

export default function ArchitecturePage() {
  return (
    <PageContainer size="wide">
      <PageHeader
        eyebrow="System design"
        title="Architecture"
        description="How an alert actually becomes an investigation, an evidence-grounded hypothesis, and a human decision: the real ARGUS system, not a hypothetical production diagram. Every component below maps to a real implementation file or an accepted runtime artifact."
      />
      <div className="pb-24">
        <SystemMapExplorer />
      </div>
    </PageContainer>
  );
}
