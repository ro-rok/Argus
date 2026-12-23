import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { PageTitle } from "@/components/primitives/typography";
import { ChaosLab } from "@/components/experiments/chaos-lab";

export const metadata: Metadata = { title: "Chaos Lab" };

export default function ChaosPage() {
  return (
    <PageContainer size="wide">
      <div className="flex flex-col gap-8 py-10 sm:py-14">
        <header className="flex flex-col gap-2">
          <PageTitle>Chaos Lab</PageTitle>
          <p className="max-w-[70ch] text-sm text-text-secondary">
            Break one service in a simulation of the testbed and read what the telemetry shows. Real fault injection runs only
            on the repository&apos;s own GitHub Actions workflow, not from this site.
          </p>
        </header>
        <ChaosLab />
      </div>
    </PageContainer>
  );
}
