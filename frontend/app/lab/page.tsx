import type { Metadata } from "next";
import { Suspense } from "react";
import { PageContainer } from "@/components/shell/page-container";
import { PageHeader } from "@/components/shell/page-header";
import { LabShell } from "@/components/lab/lab-shell";

export const metadata: Metadata = { title: "Lab" };

export default function LabPage() {
  return (
    <PageContainer size="wide">
      <PageHeader
        eyebrow="ARGUS Lab"
        title="Lab"
        description="The instrumentation surface for inspecting how ARGUS actually reasons -- grounding, model behavior, retrieval quality, evaluation, and failure analysis. Every figure below is read from an accepted artifact; where data does not exist, that is shown honestly."
      />
      {/* LabShell reads ?tab= via useSearchParams -- Next.js requires a
          Suspense boundary around any such client component so the page can
          still be statically prerendered (unlike /incidents/[incidentId],
          which is dynamic by virtue of its route segment and never hits
          this static-prerender path). */}
      <Suspense fallback={null}>
        <LabShell />
      </Suspense>
    </PageContainer>
  );
}
