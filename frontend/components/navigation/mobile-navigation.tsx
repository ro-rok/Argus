"use client";

import { useState } from "react";
import Link from "next/link";
import { Menu } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { NavLink } from "@/components/navigation/nav-link";
import { ModeToggle } from "@/components/navigation/mode-toggle";
import { SHOWCASE } from "@/lib/showcase";
import { GUIDE_NAV_ITEMS, PRIMARY_NAV_ITEMS, WORKSPACE_NAV_ITEMS } from "@/components/navigation/nav-config";

/** Shared with the other tabs in the bar this menu sits in. */
export const TAB_CLASS =
  "grid h-15 w-full touch-manipulation content-center justify-items-center gap-1 text-xs text-text-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring";

export function MobileNavigation() {
  const [open, setOpen] = useState(false);

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger
        render={<button type="button" className={TAB_CLASS} aria-label="Menu, open navigation menu" />}
      >
        <Menu className="size-5" aria-hidden="true" />
        Menu
      </SheetTrigger>
      <SheetContent side="right" className="w-72 border-rule-standard bg-surface-rail shadow-elevated">
        <SheetHeader>
          <SheetTitle className="text-sm font-semibold tracking-[0.3em] text-text-primary">ARGUS</SheetTitle>
        </SheetHeader>
        <nav aria-label="Mobile" className="flex flex-col gap-0 border-y border-rule-standard px-4 py-2">
          {PRIMARY_NAV_ITEMS.map((item) => (
            <NavLink
              key={item.href}
              href={item.href}
              onNavigate={() => setOpen(false)}
              className="rounded-sm px-3 py-2.5 hover:bg-surface-hover"
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        {SHOWCASE ? null : (
        <nav aria-label="Workspace" className="flex flex-col gap-0 border-b border-rule-standard px-4 py-2">
          <span className="px-3 pt-1 pb-1.5 text-xs inline-block first-letter:uppercase text-text-muted">Workspace</span>
          {[...WORKSPACE_NAV_ITEMS.filter((item) => !PRIMARY_NAV_ITEMS.some((primary) => primary.href === item.href)), ...GUIDE_NAV_ITEMS].map((item) => (
            <NavLink
              key={item.href}
              href={item.href}
              onNavigate={() => setOpen(false)}
              className="rounded-sm px-3 py-2.5 hover:bg-surface-hover"
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        )}
        <div className="mt-4 flex flex-col gap-4 border-t border-rule-standard px-4 pt-4">
          <ModeToggle />
          {SHOWCASE ? null : (
            <Button onClick={() => setOpen(false)} nativeButton={false} render={<Link href="/investigate" />}>
              Start Investigation
            </Button>
          )}
        </div>
      </SheetContent>
    </Sheet>
  );
}
