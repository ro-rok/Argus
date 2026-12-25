"use client";

import { useRouter } from "next/navigation";
import { Home, Compass, Layers, FlaskConical, Network, GraduationCap, BookOpenText, Wrench, LayoutDashboard, ShieldCheck, Server, Columns2, SunMoon } from "lucide-react";
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
  CommandSeparator,
} from "@/components/ui/command";
import { SHOWCASE } from "@/lib/showcase";
import { GUIDE_NAV_ITEMS, PRIMARY_NAV_ITEMS, WORKSPACE_NAV_ITEMS } from "@/components/navigation/nav-config";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useTheme } from "@/lib/hooks/use-theme";

const NAV_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  "/dashboard": LayoutDashboard,
  "/approvals": ShieldCheck,
  "/services": Server,
  "/compare": Columns2,
  "/investigate": Compass,
  "/incidents": Layers,
  "/lab": FlaskConical,
  "/architecture": Network,
  "/engineering": GraduationCap,
};

/**
 * The cmdk-dependent contents of the command palette, split out of
 * `CommandPalette` so its chunk (cmdk + the dialog primitives) is only
 * fetched once the palette is actually opened, instead of shipping in
 * every route's initial bundle for a dialog most loads never open.
 */
export default function CommandPaletteDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const router = useRouter();
  const { mode, toggleMode } = usePresentationMode();
  const { theme, toggleTheme } = useTheme();

  function runCommand(action: () => void) {
    onOpenChange(false);
    action();
  }

  return (
    <CommandDialog
      open={open}
      onOpenChange={onOpenChange}
      title="Command palette"
      description="Jump to a page or change preferences"
    >
      <CommandInput placeholder="Type a command or search..." />
      <CommandList>
        <CommandEmpty>No results found.</CommandEmpty>
        <CommandGroup heading="Navigate">
          {SHOWCASE ? null : (
            <CommandItem onSelect={() => runCommand(() => router.push("/"))}>
              <Home className="size-4" />
              Open Home
            </CommandItem>
          )}
          {[...PRIMARY_NAV_ITEMS, ...GUIDE_NAV_ITEMS].map((item) => {
            const Icon = NAV_ICONS[item.href] ?? BookOpenText;
            return (
              <CommandItem key={item.href} onSelect={() => runCommand(() => router.push(item.href))}>
                <Icon className="size-4" />
                Open {item.label}
              </CommandItem>
            );
          })}
        </CommandGroup>
        <CommandSeparator />
        {SHOWCASE ? null : (
        <CommandGroup heading="Workspace">
          {WORKSPACE_NAV_ITEMS.filter((item) => !PRIMARY_NAV_ITEMS.some((primary) => primary.href === item.href)).map((item) => {
            const Icon = NAV_ICONS[item.href] ?? BookOpenText;
            return (
              <CommandItem key={item.href} onSelect={() => runCommand(() => router.push(item.href))}>
                <Icon className="size-4" />
                Open {item.label}
              </CommandItem>
            );
          })}
        </CommandGroup>
        )}
        {SHOWCASE ? null : <CommandSeparator />}
        <CommandGroup heading="Preferences">
          <CommandItem onSelect={() => runCommand(toggleTheme)}>
            <SunMoon className="size-4" />
            {theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
          </CommandItem>
          <CommandItem onSelect={() => runCommand(toggleMode)}>
            <Wrench className="size-4" />
            {mode === "story" ? "Switch to Engineering Mode" : "Switch to Story Mode"}
          </CommandItem>
        </CommandGroup>
      </CommandList>
    </CommandDialog>
  );
}
