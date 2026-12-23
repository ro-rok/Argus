"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { WORKSPACE_NAV_ITEMS } from "@/components/navigation/nav-config";
import { PageHeader } from "@/components/shell/page-header";
import { useInvestigationIndex } from "@/lib/hooks/use-investigation-index";
import { cn } from "@/lib/utils";

/** Section navigation shared by the workspace routes (Dashboard, Approvals,
 * Services, Compare), so they read as one area of the product. */
export function WorkspaceSubnav() {
  const pathname = usePathname();
  const index = useInvestigationIndex();
  // Only a real, loaded count is shown; while loading or unavailable the
  // badge is simply absent rather than a misleading 0.
  const awaiting = index.live.state === "ready" ? index.entries.filter((entry) => entry.source === "live" && entry.statusGroup === "awaiting_approval").length : null;
  const counts: Partial<Record<string, number | null>> = { "/approvals": awaiting };
  return (
    <nav aria-label="Workspace sections" className="-mb-px flex gap-1 overflow-x-auto border-b border-rule-standard [scrollbar-width:none]">
      {WORKSPACE_NAV_ITEMS.map((item) => {
        const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
        const count = counts?.[item.href];
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "inline-flex h-10 shrink-0 items-center gap-2 border-b-2 px-3 text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring",
              active ? "border-text-primary text-text-primary" : "border-transparent text-text-muted hover:border-rule-emphasized hover:text-text-secondary",
            )}
          >
            {item.label}
            {count !== undefined && count !== null ? (
              <span className={cn("rounded-sm px-1 font-mono text-[0.6875rem] tabular-nums", count > 0 && item.href === "/approvals" ? "bg-semantic-human/15 text-semantic-human" : "text-text-muted")}>
                {count}
              </span>
            ) : null}
          </Link>
        );
      })}
    </nav>
  );
}

/** Page header plus the workspace section navigation. */
export function WorkspaceHeader({ eyebrow = "Investigation workspace", title, description, actions }: { eyebrow?: string; title: string; description: string; actions?: ReactNode }) {
  return (
    <div className="flex flex-col">
      <PageHeader eyebrow={eyebrow} title={title} description={description} actions={actions} className="border-b-0 pt-8 pb-5 sm:pt-10" />
      <WorkspaceSubnav />
    </div>
  );
}
