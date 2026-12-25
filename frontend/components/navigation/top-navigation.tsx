import Link from "next/link";
import { Button } from "@/components/ui/button";
import { NavLink } from "@/components/navigation/nav-link";
import { PRIMARY_NAV_ITEMS } from "@/components/navigation/nav-config";
import { ModeToggle } from "@/components/navigation/mode-toggle";
import { CommandPalette } from "@/components/navigation/command-palette";
import { ThemeToggle } from "@/components/navigation/theme-toggle";
import { BackendHealthBadge } from "@/components/shell/backend-health-badge";
import { ArgusMark } from "@/components/shell/argus-mark";
import { SHOWCASE } from "@/lib/showcase";
import { cn } from "@/lib/utils";

const REFERENCE_PAGES = new Set<string>(["/architecture", "/engineering"]);

/**
 * Primary top navigation (Phase E). Sticky, restrained -- no oversized
 * header. Desktop shows the full link row; mobile collapses to
 * the tab bar at the foot of the screen
 * (see MobileTabBar). Active route is exposed both visually (via
 * NavLink) and semantically (`aria-current="page"`).
 */
export function TopNavigation() {
  return (
    <header className="sticky top-0 z-40 border-b border-rule-standard bg-edge print:hidden">
      <div className="mx-auto flex h-14 max-w-[1760px] items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
        <div className="flex min-w-0 items-center gap-5">
          <Link
            href="/"
            className="inline-flex min-h-11 items-center gap-2.5 text-sm font-semibold tracking-[0.3em] text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring rounded-sm"
          >
            <ArgusMark />
            ARGUS
          </Link>
          <nav aria-label="Primary" className="hidden items-center gap-4 lg:flex xl:gap-5">
            {PRIMARY_NAV_ITEMS.map((item) => (
              <NavLink
                key={item.href}
                href={item.href}
                // The two reference pages join the bar when there is room; they
                // stay in the command palette, menu and homepage below that.
                className={cn("whitespace-nowrap", !SHOWCASE && REFERENCE_PAGES.has(item.href) && "hidden min-[1520px]:block")}
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="flex shrink-0 items-center gap-2.5">
          <CommandPalette />
          {SHOWCASE ? null : <BackendHealthBadge className="hidden min-[1200px]:inline-flex" />}
          {/* Narrower windows change this from the menu or the command palette. */}
          <ModeToggle className="hidden min-[1400px]:flex" />
          <ThemeToggle />
          {SHOWCASE ? null : (
            <Button size="sm" className="hidden sm:inline-flex" nativeButton={false} render={<Link href="/investigate" />}>
              Start Investigation
            </Button>
          )}
        </div>
      </div>
    </header>
  );
}
