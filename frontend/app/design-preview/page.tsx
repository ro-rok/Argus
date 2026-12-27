import type { Metadata } from "next";
import Link from "next/link";
import { DESIGNS } from "@/lib/design-preview/designs";
import { PageContainer } from "@/components/shell/page-container";
import { PageTitle } from "@/components/primitives/typography";

export const metadata: Metadata = { title: "Design preview" };

export default function DesignPreviewPage() {
  return (
    <PageContainer size="prose">
      <div className="flex flex-col gap-5 py-8">
        <PageTitle>Design preview</PageTitle>
        <p className="text-sm text-text-secondary">
          Five ways to present the same recorded experiments. They share data and components; the current pages are unchanged.
        </p>
        <ul className="border-t border-rule-standard">
          {DESIGNS.map((design, i) => (
            <li key={design.id} className="border-b border-rule-standard">
              <Link href={`/design-preview/${design.id}`} className="block py-3 hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring">
                <span className="text-sm font-medium text-text-primary">{String.fromCharCode(65 + i)}. {design.name}</span>
                <span className="block text-sm text-text-muted">{design.blurb}</span>
              </Link>
            </li>
          ))}
        </ul>
        <Link href="/design-preview/failures" className="text-sm text-text-primary underline underline-offset-2">
          Investigations that failed, and why
        </Link>
      </div>
    </PageContainer>
  );
}
