import { describe, expect, it, beforeEach } from "vitest";
import { act, render, renderHook, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  usePresentationModeStore,
  bootstrapPresentationModeHydration,
  __resetHydrationBootstrapForTests,
} from "@/stores/presentation-mode";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { ModeToggle } from "@/components/navigation/mode-toggle";

function resetStoreForTest() {
  localStorage.clear();
  usePresentationModeStore.setState({ mode: "story", hasHydrated: false });
  __resetHydrationBootstrapForTests();
}

describe("presentation mode hydration boundary", () => {
  beforeEach(() => {
    resetStoreForTest();
  });

  it("reports story mode before hydration completes, even if localStorage already has a persisted engineering preference", () => {
    localStorage.setItem("argus-presentation-mode", JSON.stringify({ state: { mode: "engineering" }, version: 1 }));
    // hasHydrated is still false at this point -- store was reset above.
    const { result } = renderHook(() => usePresentationMode());
    expect(result.current.mode).toBe("story");
    expect(result.current.hasHydrated).toBe(false);
    expect(result.current.isEngineering).toBe(false);
  });

  it("resolves to the persisted mode only after the hydration bootstrap runs", async () => {
    localStorage.setItem("argus-presentation-mode", JSON.stringify({ state: { mode: "engineering" }, version: 1 }));
    const { result } = renderHook(() => usePresentationMode());
    expect(result.current.mode).toBe("story");

    await act(async () => {
      bootstrapPresentationModeHydration();
      await Promise.resolve();
    });

    await waitFor(() => {
      expect(result.current.hasHydrated).toBe(true);
    });
    expect(result.current.mode).toBe("engineering");
    expect(result.current.isEngineering).toBe(true);
  });

  it("toggling persists the new mode to localStorage", async () => {
    const user = userEvent.setup();
    await act(async () => {
      bootstrapPresentationModeHydration();
      await Promise.resolve();
    });

    render(<ModeToggle />);
    const toggle = await screen.findByRole("switch");
    expect(toggle).toHaveAttribute("aria-checked", "false");

    await user.click(toggle);

    await waitFor(() => {
      expect(usePresentationModeStore.getState().mode).toBe("engineering");
    });

    const stored = JSON.parse(localStorage.getItem("argus-presentation-mode") ?? "{}");
    expect(stored.state.mode).toBe("engineering");
  });

  it("ModeToggle never throws or mismatches when rendered before hydration bootstrap runs", () => {
    // Simulates the server-render-then-first-client-paint window.
    expect(() => render(<ModeToggle />)).not.toThrow();
    expect(screen.getByRole("switch")).toHaveAttribute("aria-checked", "false");
  });
});

describe("usePresentationModeStore defaults", () => {
  beforeEach(() => {
    resetStoreForTest();
  });

  it("defaults to story mode with hasHydrated false", () => {
    const state = usePresentationModeStore.getState();
    expect(state.mode).toBe("story");
    expect(state.hasHydrated).toBe(false);
  });

  it("toggleMode flips between story and engineering", () => {
    const { toggleMode } = usePresentationModeStore.getState();
    act(() => toggleMode());
    expect(usePresentationModeStore.getState().mode).toBe("engineering");
    act(() => toggleMode());
    expect(usePresentationModeStore.getState().mode).toBe("story");
  });
});
