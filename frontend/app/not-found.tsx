import type { Metadata } from "next";
import Link from "next/link";
import { PageContainer } from "@/components/shell/page-container";
import { PageHeader } from "@/components/shell/page-header";
import { Button } from "@/components/ui/button";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <PageContainer>
      <PageHeader title="Page not found" description="Nothing is published at this address. The recorded incidents are the best place to start." />
      <p className="flex flex-wrap gap-3 pb-16">
        <Button nativeButton={false} render={<Link href="/incidents" />}>
          Recorded incidents
        </Button>
        <Button variant="outline" nativeButton={false} render={<Link href="/" />}>
          Home
        </Button>
      </p>
    </PageContainer>
  );
}
