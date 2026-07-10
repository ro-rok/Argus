import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { PageHeader } from "@/components/shell/page-header";
import { LiveIncidentsSection, ShowcaseIncidentsSection } from "@/components/theater/incidents-list";

export const metadata: Metadata = { title: "Incidents" };

export default function IncidentsPage() {
  return (
    <PageContainer size="wide">
      <PageHeader
        eyebrow="Investigation gallery"
        title="Incidents"
        description="Live investigations tracked by the ARGUS backend, plus five real chaos incidents that replay instantly with no backend required."
      />
      <div className="flex flex-col gap-12 pb-20">
        <LiveIncidentsSection />
        <ShowcaseIncidentsSection />
      </div>
    </PageContainer>
  );
}
