import Link from "next/link";
import { Button } from "@/components/ui/button";
import { NavLink } from "@/components/navigation/nav-link";
import { PRIMARY_NAV_ITEMS } from "@/components/navigation/nav-config";
import { ModeToggle } from "@/components/navigation/mode-toggle";
import { CommandPalette } from "@/components/navigation/command-palette";
import { MobileNavigation } from "@/components/navigation/mobile-navigation";
import { BackendHealthBadge } from "@/components/shell/backend-health-badge";

/**
 * Primary top navigation (Phase E). Sticky, restrained -- no oversized
 * header. Desktop shows the full link row; mobile collapses to
 * MobileNavigation's sheet. Active route is exposed both visually (via
 * NavLink) and semantically (`aria-current="page"`).
 */
export function TopNavigation() {
  return (
    <header className="sticky top-0 z-40 border-b border-border-subtle bg-bg-base/85 backdrop-blur-sm">
      <div className="mx-auto flex h-14 max-w-[1400px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <div className="flex items-center gap-8">
          <Link
            href="/"
            className="font-mono text-sm font-semibold tracking-[0.2em] text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring rounded-sm"
          >
            ARGUS
          </Link>
          <nav aria-label="Primary" className="hidden items-center gap-6 md:flex">
            {PRIMARY_NAV_ITEMS.map((item) => (
              <NavLink key={item.href} href={item.href}>
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="flex items-center gap-3">
          <CommandPalette />
          <BackendHealthBadge className="hidden lg:inline-flex" />
          <ModeToggle className="hidden md:flex" />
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
