"use client";

import { usePathname } from "next/navigation";
import { PRIMARY_NAV_ITEMS } from "@/components/navigation/nav-config";

const ROUTE_LABELS: Record<string, string> = {
  "/": "Overview",
  "/investigate": "Investigation",
  "/incidents": "Case archive",
  "/lab": "Lab",
  "/architecture": "System map",
  "/engineering": "Engineering",
};

export function RouteLabel() {
  const pathname = usePathname();
  const item = PRIMARY_NAV_ITEMS.find((candidate) => pathname === candidate.href || pathname.startsWith(`${candidate.href}/`));
  const label = item?.label ?? ROUTE_LABELS[pathname] ?? "ARGUS";

  return <span className="hidden font-mono text-[0.6875rem] uppercase tracking-[0.12em] text-text-muted xl:inline">{label}</span>;
}
