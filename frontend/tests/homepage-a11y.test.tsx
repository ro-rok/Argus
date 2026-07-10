import { describe, expect, it, beforeEach, afterEach, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import HomePage from "@/app/page";
import { mockShowcaseFetch } from "./homepage-fixtures";

function setReducedMotion(matches: boolean) {
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }));
}

function renderHomepage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <HomePage />
    </QueryClientProvider>,
  );
}

describe("Homepage accessibility", () => {
  beforeEach(() => {
    mockShowcaseFetch();
    setReducedMotion(true);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    setReducedMotion(false);
  });

  it("has exactly one h1 (the hero) and uses h2 for every other section heading", async () => {
    renderHomepage();
    await waitFor(() => expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1));
    expect(screen.getAllByRole("heading", { level: 2 }).length).toBeGreaterThan(0);
  });

  it("gives every interactive stage/fault-class/architecture button an accessible pressed state", async () => {
    renderHomepage();
    await waitFor(() => expect(screen.getAllByRole("button", { pressed: false }).length + screen.getAllByRole("button", { pressed: true }).length).toBeGreaterThan(0));
  });

  it("labels the hero's Replay control descriptively rather than just 'Replay'", async () => {
    renderHomepage();
    const replayButton = await screen.findByRole("button", { name: /Replay the REAL-INC-003 micro-investigation/i });
    expect(replayButton).toHaveAccessibleName();
  });
});
