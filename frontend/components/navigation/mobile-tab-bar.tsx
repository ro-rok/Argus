"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Compass, FlaskConical, House, Layers } from "lucide-react";
import { MobileNavigation, TAB_CLASS } from "@/components/navigation/mobile-navigation";
import { cn } from "@/lib/utils";

const TABS = [
  { label: "Home", href: "/", icon: House },
  { label: "Incidents", href: "/incidents", icon: Layers },
  { label: "Investigate", href: "/investigate", icon: Compass },
  { label: "Lab", href: "/lab", icon: FlaskConical },
];

/** Thumb navigation for phones and tablets. The Menu tab holds every other
 * destination. */
export function MobileTabBar() {
  const pathname = usePathname();
  return (
    <nav
      aria-label="Quick links"
      className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-5 border-t border-rule-standard bg-edge pb-[env(safe-area-inset-bottom)] lg:hidden print:hidden"
    >
      {TABS.map(({ label, href, icon: Icon }) => {
        const current = pathname === href || (href !== "/" && pathname.startsWith(`${href}/`));
        return (
          <Link key={href} href={href} aria-current={current ? "page" : undefined} className={cn(TAB_CLASS, current && "text-text-primary shadow-[inset_0_2px_0_var(--ink)]")}>
            <Icon className="size-5" aria-hidden="true" />
            {label}
          </Link>
        );
      })}
      <MobileNavigation />
    </nav>
  );
}
