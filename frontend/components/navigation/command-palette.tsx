"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Home, Compass, Layers, FlaskConical, Network, GraduationCap, BookOpenText, Wrench } from "lucide-react";
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
  CommandSeparator,
} from "@/components/ui/command";
import { PRIMARY_NAV_ITEMS } from "@/components/navigation/nav-config";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";

const NAV_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  "/investigate": Compass,
  "/incidents": Layers,
  "/lab": FlaskConical,
  "/architecture": Network,
  "/engineering": GraduationCap,
};

/**
 * Global Cmd/Ctrl+K command palette (Phase G). Only real, present-tense
 * commands -- no fake "Open REAL-INC-003" entries before that data exists
 * (M10.2+).
 */
export function CommandPalette() {
  const [open, setOpen] = useState(false);
  const router = useRouter();
  const { mode, toggleMode } = usePresentationMode();

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen((value) => !value);
      }
    }
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, []);

  function runCommand(action: () => void) {
    setOpen(false);
    action();
  }

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="inline-flex items-center gap-2 rounded-md border border-border-subtle bg-surface px-2.5 py-1.5 text-xs text-text-muted transition-colors hover:border-border-strong hover:text-text-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
        aria-label="Open command palette"
      >
        <span className="hidden sm:inline">Search</span>
        <kbd className="rounded border border-border-subtle bg-bg-elevated px-1.5 py-0.5 font-mono text-[10px]">
          {"⌘"}K
        </kbd>
      </button>
      <CommandDialog
        open={open}
        onOpenChange={setOpen}
        title="Command palette"
        description="Jump to a page or change preferences"
      >
        <CommandInput placeholder="Type a command or search..." />
        <CommandList>
          <CommandEmpty>No results found.</CommandEmpty>
          <CommandGroup heading="Navigate">
            <CommandItem onSelect={() => runCommand(() => router.push("/"))}>
              <Home className="size-4" />
              Open Home
            </CommandItem>
            {PRIMARY_NAV_ITEMS.map((item) => {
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
          <CommandGroup heading="Preferences">
            <CommandItem onSelect={() => runCommand(toggleMode)}>
              <Wrench className="size-4" />
              {mode === "story" ? "Switch to Engineering Mode" : "Switch to Story Mode"}
            </CommandItem>
          </CommandGroup>
        </CommandList>
      </CommandDialog>
    </>
  );
}
