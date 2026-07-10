import { describe, expect, it, vi, afterEach, beforeEach } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithQueryClient } from "./test-utils";
import { HeroSection } from "@/components/homepage/hero-section";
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

describe("HeroSection", () => {
  beforeEach(() => {
    mockShowcaseFetch();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    setReducedMotion(false);
  });

  it("jumps straight to the final real frame under prefers-reduced-motion, with meaning intact", async () => {
    setReducedMotion(true);
    renderWithQueryClient(<HeroSection />);

    await waitFor(() => {
      expect(screen.getByText("Decision reached")).toBeInTheDocument();
    });
    // evt-26's real title from the bundled REAL-INC-003 transcript.
    await waitFor(() => {
      expect(screen.getByText(/Auto-escalated/i)).toBeInTheDocument();
    });
  });

  it("exposes a labeled Replay control and a real link to the full investigation", async () => {
    setReducedMotion(true);
    renderWithQueryClient(<HeroSection />);

    const replayButton = await screen.findByRole("button", {
      name: /Replay the REAL-INC-003 micro-investigation/i,
    });
    expect(replayButton).toBeInTheDocument();

    // Rendered as a Base UI Button with `render={<Link .../>}` and
    // `nativeButton={false}` -- an anchor acting as a button, reported as
    // role="button", not "link".
    const fullInvestigationLink = screen.getByRole("button", { name: /View full investigation/i });
    expect(fullInvestigationLink).toHaveAttribute("href", "/incidents/REAL-INC-003");
  });

  it("Replay under reduced motion deterministically re-lands on the same final real stage, never a blank one", async () => {
    setReducedMotion(true);
    renderWithQueryClient(<HeroSection />);
    await screen.findByText(/Auto-escalated/i);

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /Replay the REAL-INC-003 micro-investigation/i }));

    // Under prefers-reduced-motion, Replay must not force an animated replay
    // against the user's stated preference -- it deterministically re-lands
    // on the same real final stage rather than fabricating a mid-sequence
    // state or throwing.
    await waitFor(() => {
      expect(screen.getByText(/Auto-escalated/i)).toBeInTheDocument();
    });
    expect(screen.getByText("Decision reached")).toBeInTheDocument();
  });

  it("shows an honest error state when the showcase replay fails to load", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 500, json: async () => ({}) }));
    renderWithQueryClient(<HeroSection />);

    await waitFor(() => {
      expect(screen.getByText(/could not be loaded/i)).toBeInTheDocument();
    });
  });
});
