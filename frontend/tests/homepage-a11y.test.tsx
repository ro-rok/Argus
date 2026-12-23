import { describe, expect, it, beforeEach, afterEach, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import WalkthroughPage from "@/app/walkthrough/page";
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
      <WalkthroughPage />
    </QueryClientProvider>,
  );
}

describe("Walkthrough accessibility", () => {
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

  it("hero h1 communicates the product category immediately", async () => {
    renderHomepage();
    const [heading] = await waitFor(() => screen.getAllByRole("heading", { level: 1 }));
    expect(heading).toHaveTextContent("AI incident investigation");
    expect(heading).toHaveTextContent("for distributed systems");
  });

  it("hero no longer uses 'A valid citation is not proof.' as its primary heading, but the later grounding section still does", async () => {
    renderHomepage();
    const headings = await waitFor(() => screen.getAllByRole("heading", { level: 1 }));
    for (const heading of headings) {
      expect(heading).not.toHaveTextContent("A valid citation");
    }
    expect(screen.getByRole("heading", { level: 2, name: "A valid citation is not proof" })).toBeInTheDocument();
  });

  // Phase 4 splits the narrative into eleven `next/dynamic` chapter
  // sections. Every one of them still server-renders, but in jsdom each is a
  // separate module resolution, and under full-suite parallel execution the
  // last of them can legitimately settle past RTL's default 1000ms polling
  // window. The assertion itself is unchanged; only the wall-clock room it
  // is given is.
  const DYNAMIC_SECTION_TIMEOUT = { timeout: 5000 };

  it("gives every interactive stage/fault-class/architecture button an accessible pressed state", async () => {
    renderHomepage();
    await waitFor(
      () =>
        expect(
          screen.getAllByRole("button", { pressed: false }).length +
            screen.getAllByRole("button", { pressed: true }).length,
        ).toBeGreaterThan(0),
      DYNAMIC_SECTION_TIMEOUT,
    );
  });

  it("labels the hero's Replay control descriptively rather than just 'Replay'", async () => {
    renderHomepage();
    const replayButton = await screen.findByRole("button", { name: /Replay the REAL-INC-003 micro-investigation/i });
    expect(replayButton).toHaveAccessibleName();
  });
});
