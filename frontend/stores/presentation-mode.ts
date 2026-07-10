"use client";

import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

/**
 * Story Mode / Engineering Mode (Phase F). Exactly two modes -- no
 * per-panel technical toggles.
 *
 * Hydration strategy (explicit, tested -- see tests/presentation-mode.test.tsx):
 * `skipHydration: true` means the store NEVER touches localStorage during
 * store creation, so server render and the client's first paint both use
 * the same default ("story") with zero risk of a hydration mismatch. A
 * dedicated client-only bootstrap effect
 * (components/providers/app-providers.tsx's `PresentationModeHydrationGate`)
 * calls `bootstrapPresentationModeHydration()` after mount, and
 * `hasHydrated` flips to true only once that completes. Consumers that
 * must not flash unpersisted content should gate on `hasHydrated`
 * (`usePresentationMode()` already does this for `mode`/`isEngineering`).
 *
 * Both `persist.rehydrate()` and `persist.onFinishHydration()` are
 * deliberately called ONLY from inside that mount-time effect, never at
 * module top-level -- calling `.persist.onFinishHydration()` eagerly at
 * module scope crashed `next build`'s server-side prerendering of
 * `/_not-found` (`Cannot read properties of undefined (reading
 * 'onFinishHydration')`), since this module's code still executes during
 * SSR despite the "use client" directive (that directive controls the
 * client/server boundary and bundling, not whether the module runs during
 * the server render pass). Deferring every `.persist.*` call to a
 * definitely-browser, definitely-mounted effect sidesteps that ordering
 * question entirely and matches zustand's own documented SSR guidance.
 */

export type PresentationMode = "story" | "engineering";

type PresentationModeState = {
  mode: PresentationMode;
  hasHydrated: boolean;
  setMode: (mode: PresentationMode) => void;
  toggleMode: () => void;
  _setHasHydrated: (value: boolean) => void;
};

export const usePresentationModeStore = create<PresentationModeState>()(
  persist(
    (set) => ({
      mode: "story",
      hasHydrated: false,
      setMode: (mode) => set({ mode }),
      toggleMode: () => set((state) => ({ mode: state.mode === "story" ? "engineering" : "story" })),
      _setHasHydrated: (value) => set({ hasHydrated: value }),
    }),
    {
      name: "argus-presentation-mode",
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({ mode: state.mode }),
      skipHydration: true,
      version: 1,
    },
  ),
);

let hydrationBootstrapped = false;

/** Called exactly once by the client-only hydration bootstrap
 * (components/providers/app-providers.tsx). Idempotent -- a second call
 * (e.g. from React strict-mode double-invoking effects in development) is
 * a safe no-op. */
export function bootstrapPresentationModeHydration() {
  if (hydrationBootstrapped) {
    return;
  }
  hydrationBootstrapped = true;
  usePresentationModeStore.persist.onFinishHydration((state) => {
    state._setHasHydrated(true);
  });
  usePresentationModeStore.persist.rehydrate();
}

/** Test-only seam -- resets the module-level idempotency guard so
 * `bootstrapPresentationModeHydration()` can be exercised fresh across
 * multiple test cases in the same file. Never imported by application
 * code. */
export function __resetHydrationBootstrapForTests() {
  hydrationBootstrapped = false;
}
