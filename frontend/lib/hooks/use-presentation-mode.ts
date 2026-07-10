"use client";

import { usePresentationModeStore, type PresentationMode } from "@/stores/presentation-mode";

export type UsePresentationModeResult = {
  /** Always "story" until hydration completes, regardless of what is
   * persisted -- guarantees the client's first paint matches the server's. */
  mode: PresentationMode;
  hasHydrated: boolean;
  isEngineering: boolean;
  setMode: (mode: PresentationMode) => void;
  toggleMode: () => void;
};

/**
 * The canonical, hydration-safe API for reading/setting Story vs.
 * Engineering mode. Never read `usePresentationModeStore` directly outside
 * this hook (and the hydration bootstrap) -- this is the one place that
 * enforces "report story mode until hydration has genuinely completed."
 */
export function usePresentationMode(): UsePresentationModeResult {
  const mode = usePresentationModeStore((state) => state.mode);
  const hasHydrated = usePresentationModeStore((state) => state.hasHydrated);
  const setMode = usePresentationModeStore((state) => state.setMode);
  const toggleMode = usePresentationModeStore((state) => state.toggleMode);

  const resolvedMode: PresentationMode = hasHydrated ? mode : "story";

  return {
    mode: resolvedMode,
    hasHydrated,
    isEngineering: resolvedMode === "engineering",
    setMode,
    toggleMode,
  };
}
