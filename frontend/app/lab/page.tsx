import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { PageHeader } from "@/components/shell/page-header";
import { StatusBadge } from "@/components/status/status-badge";

export const metadata: Metadata = { title: "Lab" };

const LAB_AREAS = [
  { name: "Grounding", detail: "Structural and semantic claim-evidence validation." },
  { name: "Models", detail: "Production and shadow model comparisons on identical evidence." },
  { name: "Retrieval", detail: "Hybrid vector + keyword runbook/postmortem retrieval." },
  { name: "Evaluation", detail: "Frozen benchmark scoring and calibration." },
  { name: "Failure Analysis", detail: "Forensic breakdowns of real diagnostic misses." },
];

export default function LabPage() {
  return (
    <PageContainer size="wide">
      <PageHeader
        eyebrow="ARGUS Lab"
        title="Lab"
        description="The instrumentation surface for inspecting how ARGUS actually reasons -- grounding, model behavior, retrieval quality, evaluation, and failure analysis."
      />
      <div className="grid grid-cols-1 gap-3 pb-20 sm:grid-cols-2 lg:grid-cols-3">
        {LAB_AREAS.map((area) => (
          <div
            key={area.name}
            className="flex flex-col gap-3 rounded-lg border border-border-subtle bg-surface p-4"
          >
            <div className="flex items-center justify-between">
              <p className="font-mono text-sm text-text-primary">{area.name}</p>
              <StatusBadge status="unavailable" label="Not connected" />
            </div>
            <p className="text-sm text-text-muted">{area.detail}</p>
          </div>
        ))}
      </div>
    </PageContainer>
  );
}
