"use client";

import { Switch } from "@/components/ui/switch";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { cn } from "@/lib/utils";

/**
 * The one Story/Engineering toggle (Phase F) -- not seven technical
 * toggles. `usePresentationMode()` already resolves to "story" until
 * hydration completes, so this control is safe to render unconditionally
 * on every route without a hydration mismatch.
 */
export function ModeToggle({ className }: { className?: string }) {
  const { mode, isEngineering, toggleMode } = usePresentationMode();

  return (
    <div className={cn("flex items-center gap-2 rounded-md border border-rule-quiet bg-surface-annotation px-2 py-1", className)}>
      <span
        id="mode-toggle-story-label"
        className={cn("text-[0.6875rem] font-medium transition-colors", !isEngineering ? "text-text-primary" : "text-text-muted")}
      >
        Story
      </span>
      <Switch
        checked={isEngineering}
        onCheckedChange={toggleMode}
        aria-labelledby="mode-toggle-story-label mode-toggle-engineering-label"
        aria-label={`Presentation mode: ${mode}. Toggle to switch.`}
      />
      <span
        id="mode-toggle-engineering-label"
        className={cn("text-[0.6875rem] font-medium transition-colors", isEngineering ? "text-text-primary" : "text-text-muted")}
      >
        Engineering
      </span>
    </div>
  );
}
