import type { Metadata } from "next";
import Link from "next/link";
import { PageContainer } from "@/components/shell/page-container";
import { ServiceDetail } from "@/components/workspace/services-view";
import { WorkspaceHeader } from "@/components/workspace/workspace-subnav";

export async function generateMetadata({ params }: { params: Promise<{ service: string }> }): Promise<Metadata> {
  const { service } = await params;
  return { title: decodeURIComponent(service) };
}

export default async function ServiceDetailPage({ params }: { params: Promise<{ service: string }> }) {
  const { service } = await params;
  const name = decodeURIComponent(service);
  return (
    <PageContainer size="wide">
      <WorkspaceHeader
        eyebrow="Service"
        title={name}
        description="Investigations touching this service, live and accepted, and the role ARGUS's claims gave it."
        actions={
          <Link href="/services" className="text-sm font-medium text-text-secondary underline-offset-4 hover:text-text-primary hover:underline">
            All services
          </Link>
        }
      />
      <div className="pt-6 pb-20">
        <ServiceDetail name={name} />
      </div>
    </PageContainer>
  );
}
