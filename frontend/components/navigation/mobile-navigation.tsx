"use client";

import { useState } from "react";
import Link from "next/link";
import { Menu } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { NavLink } from "@/components/navigation/nav-link";
import { ModeToggle } from "@/components/navigation/mode-toggle";
import { PRIMARY_NAV_ITEMS, WORKSPACE_NAV_ITEMS } from "@/components/navigation/nav-config";

export function MobileNavigation() {
  const [open, setOpen] = useState(false);

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger
        render={<Button variant="ghost" size="icon" className="lg:hidden" aria-label="Open navigation menu" />}
      >
        <Menu className="size-5" />
      </SheetTrigger>
      <SheetContent side="right" className="w-72 border-rule-standard bg-surface-rail shadow-elevated">
        <SheetHeader>
          <SheetTitle className="font-mono text-sm tracking-wider text-text-primary">ARGUS</SheetTitle>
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
        <nav aria-label="Workspace" className="flex flex-col gap-0 border-b border-rule-standard px-4 py-2">
          <span className="px-3 pt-1 pb-1.5 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-text-muted">Workspace</span>
          {WORKSPACE_NAV_ITEMS.filter((item) => !PRIMARY_NAV_ITEMS.some((primary) => primary.href === item.href)).map((item) => (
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
        <div className="mt-4 flex flex-col gap-4 border-t border-rule-standard px-4 pt-4">
          <ModeToggle />
          <Button onClick={() => setOpen(false)} nativeButton={false} render={<Link href="/investigate" />}>
            Start Investigation
          </Button>
        </div>
      </SheetContent>
    </Sheet>
  );
}
