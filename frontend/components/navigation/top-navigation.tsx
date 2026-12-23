import Link from "next/link";
import { Button } from "@/components/ui/button";
import { NavLink } from "@/components/navigation/nav-link";
import { PRIMARY_NAV_ITEMS } from "@/components/navigation/nav-config";
import { ModeToggle } from "@/components/navigation/mode-toggle";
import { CommandPalette } from "@/components/navigation/command-palette";
import { MobileNavigation } from "@/components/navigation/mobile-navigation";
import { BackendHealthBadge } from "@/components/shell/backend-health-badge";
import { RouteLabel } from "@/components/navigation/route-label";

/**
 * Primary top navigation (Phase E). Sticky, restrained -- no oversized
 * header. Desktop shows the full link row; mobile collapses to
 * MobileNavigation's sheet. Active route is exposed both visually (via
 * NavLink) and semantically (`aria-current="page"`).
 */
export function TopNavigation() {
  return (
    <header className="sticky top-0 z-40 border-b border-rule-standard bg-bg-base/95 print:hidden">
      <div className="mx-auto flex h-14 max-w-[1440px] items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
        <div className="flex min-w-0 items-center gap-5">
          <Link
            href="/"
            className="font-mono text-sm font-semibold tracking-[0.18em] text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring rounded-sm"
          >
            ARGUS
          </Link>
          <span aria-hidden="true" className="hidden h-4 w-px bg-rule-emphasized xl:block" />
          <RouteLabel />
          <nav aria-label="Primary" className="hidden items-center gap-5 lg:flex">
            {PRIMARY_NAV_ITEMS.map((item) => (
              <NavLink key={item.href} href={item.href}>
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="flex shrink-0 items-center gap-2.5">
          <CommandPalette />
          <BackendHealthBadge className="hidden lg:inline-flex" />
          <ModeToggle className="hidden lg:flex" />
          <Button
            size="sm"
            className="hidden sm:inline-flex"
            nativeButton={false}
            render={<Link href="/investigate" />}
          >
            Start Investigation
          </Button>
          <MobileNavigation />
        </div>
      </div>
    </header>
  );
}
