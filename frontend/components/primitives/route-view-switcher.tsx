"use client";

import { useRef, type KeyboardEvent, type ReactNode } from "react";
import { motion } from "motion/react";
import { SlideWorkspaceChange } from "@/components/motion/primitives";
import { useReducedMotionSafe } from "@/lib/hooks/use-reduced-motion-safe";
import { MOTION_CATEGORY } from "@/lib/motion/tokens";
import { cn } from "@/lib/utils";

/**
 * Phase 5: the one accessible view/tab switcher shared by every operational
 * route that exposes a small set of named lenses over the same subject
 * (`/incidents` corpus views, `/lab` workbench tabs). It is deliberately a
 * *switcher*, not a page template: routes whose primary interaction is
 * spatial selection (the Architecture map, the Engineering spine) do not use
 * it.
 *
 * Behaviour is identical to the two hand-rolled tablists it replaces: full
 * WAI-ARIA tab semantics, roving tabindex, Arrow/Home/End navigation, one
 * rendered `role="tabpanel"` per active view, and `id`s of the exact shape
 * `${idPrefix}-tab-${id}` / `${idPrefix}-panel-${id}` the existing Playwright
 * and vitest suites assert against. The `motion` handoff is `control`
 * (220ms) and collapses to an instant swap under reduced motion.
 */

export interface RouteView<Id extends string> {
  id: Id;
  label: string;
}

interface RouteViewSwitcherProps<Id extends string> {
  /** Accessible name for the tablist (e.g. "Incident corpus views"). */
  label: string;
  /** `id` namespace: tabs become `${idPrefix}-tab-${id}`, the panel
   * `${idPrefix}-panel-${id}`. */
  idPrefix: string;
  views: readonly RouteView<Id>[];
  activeView: Id;
  onSelect: (id: Id) => void;
  /** Active panel content. */
  children: ReactNode;
  /** Optional quiet trailing content in the rail (e.g. a provenance note),
   * never interactive tab content. */
  rail?: ReactNode;
  className?: string;
}

export function RouteViewSwitcher<Id extends string>({
  label,
  idPrefix,
  views,
  activeView,
  onSelect,
  children,
  rail,
  className,
}: RouteViewSwitcherProps<Id>) {
  const tabRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const shouldReduceMotion = useReducedMotionSafe();

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    let nextIndex: number | null = null;
    if (event.key === "ArrowRight") nextIndex = (index + 1) % views.length;
    else if (event.key === "ArrowLeft") nextIndex = (index - 1 + views.length) % views.length;
    else if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = views.length - 1;
    if (nextIndex === null) return;

    event.preventDefault();
    const next = views[nextIndex].id;
    onSelect(next);
    tabRefs.current[next]?.focus();
  };

  return (
    <div className={cn("flex flex-col gap-8", className)}>
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2 border-b border-rule-standard">
        <div role="tablist" aria-label={label} className="flex flex-wrap gap-x-5 gap-y-1">
          {views.map((view, index) => {
            const isActive = view.id === activeView;
            return (
              <button
                key={view.id}
                ref={(element) => {
                  tabRefs.current[view.id] = element;
                }}
                role="tab"
                id={`${idPrefix}-tab-${view.id}`}
                aria-selected={isActive}
                aria-controls={`${idPrefix}-panel-${view.id}`}
                tabIndex={isActive ? 0 : -1}
                type="button"
                onClick={() => onSelect(view.id)}
                onKeyDown={(event) => handleKeyDown(event, index)}
                className={cn(
                  "relative -mb-px border-b-2 px-0.5 py-2.5 font-mono text-xs uppercase tracking-[0.14em] transition-colors duration-[var(--motion-control)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
                  // The static rule stays the source of truth for the
                  // selected tab under reduced motion, and is the fallback
                  // the moving indicator is drawn on top of otherwise.
                  isActive
                    ? shouldReduceMotion
                      ? "border-text-primary text-text-primary"
                      : "border-transparent text-text-primary"
                    : "border-transparent text-text-muted hover:text-text-secondary",
                )}
              >
                {view.label}
                {/* Selection as one mark that travels between tabs rather
                    than eight that blink. Purely visual: `aria-selected`
                    and the roving tabindex remain the whole contract, and
                    the element contributes no text, so a tab's accessible
                    name is still exactly its label. */}
                {isActive && !shouldReduceMotion ? (
                  <motion.span
                    layoutId={`${idPrefix}-tab-indicator`}
                    aria-hidden="true"
                    className="absolute inset-x-0 bottom-[-2px] h-0.5 bg-text-primary"
                    transition={MOTION_CATEGORY.selection}
                  />
                ) : null}
              </button>
            );
          })}
        </div>
        {rail ? <div className="pb-2 text-text-muted">{rail}</div> : null}
      </div>

      <div
        id={`${idPrefix}-panel-${activeView}`}
        role="tabpanel"
        aria-labelledby={`${idPrefix}-tab-${activeView}`}
        tabIndex={0}
        // `min-w-0` + `overflow-x-clip` make the panel a hard horizontal
        // boundary: dense tables inside still scroll within their own
        // `overflow-x-auto` wrapper, but a wide child can never widen the
        // document. This is a scoped layout boundary, not document-level
        // overflow hiding.
        className="min-w-0 overflow-x-clip"
      >
        <SlideWorkspaceChange className="min-w-0" motionKey={activeView}>
          {children}
        </SlideWorkspaceChange>
      </div>
    </div>
  );
}
