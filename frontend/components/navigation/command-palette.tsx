"use client";

import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import { Search } from "lucide-react";

const CommandPaletteDialog = dynamic(() => import("@/components/navigation/command-palette-dialog"), {
  ssr: false,
});

/**
 * Global Cmd/Ctrl+K command palette (Phase G). Only real, present-tense
 * commands -- no fake "Open REAL-INC-003" entries before that data exists
 * (M10.2+).
 *
 * The trigger button here is the only part every route pays for up front.
 * `CommandPaletteDialog` (cmdk and its dialog internals) is dynamically
 * imported and mounted on first open, not before -- a closed palette has no
 * visible content, so deferring its chunk costs nothing and keeps cmdk out
 * of every route's initial bundle.
 */
export function CommandPalette() {
  const [open, setOpen] = useState(false);
  const [hasOpened, setHasOpened] = useState(false);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setHasOpened(true);
        setOpen((value) => !value);
      }
    }
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, []);

  return (
    <>
      <button
        type="button"
        onClick={() => {
          setHasOpened(true);
          setOpen(true);
        }}
        className="inline-flex items-center justify-center gap-2 rounded-md border border-rule-standard max-sm:size-11 max-sm:border-transparent max-sm:bg-transparent max-sm:p-0 bg-surface-annotation px-2.5 py-1.5 text-xs text-text-muted transition-colors hover:border-border-strong hover:text-text-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
      >
        <Search className="size-[1.125rem] sm:hidden" aria-hidden="true" />
        <span className="max-sm:sr-only lg:max-xl:sr-only">Search</span>
        <span className="sr-only">, open command palette</span>
        <kbd aria-hidden="true" className="hidden sm:inline-block rounded-sm border border-rule-quiet bg-surface-field px-1.5 py-0.5 font-mono text-xs">
          {"⌘"}K
        </kbd>
      </button>
      {hasOpened ? <CommandPaletteDialog open={open} onOpenChange={setOpen} /> : null}
    </>
  );
}
