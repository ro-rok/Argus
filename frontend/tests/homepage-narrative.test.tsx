import { describe, expect, it, beforeEach, afterEach, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import WalkthroughPage from "@/app/walkthrough/page";
import { HOMEPAGE_CHAPTERS } from "@/lib/homepage/chapters";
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

/** The narrative is split across eleven `next/dynamic` chapter sections; in
 * jsdom each is a separate module resolution, so the last of them can settle
 * past RTL's default polling window. This is module-resolution latency in the
 * test environment, not animation gating (production server-renders these).
 * These waits target the chapter SHELLS (headings, anchors, the rail), which
 * are not lazy and land quickly; the one test that asserts deep lazy chapter
 * BODY content carries its own larger window (see Phase 7 QA). Kept well under
 * each test's own budget so `waitFor` can still report what is missing. */
const NARRATIVE_TIMEOUT = { timeout: 20_000 };

describe("Homepage narrative structure (Phase 4)", () => {
  beforeEach(() => {
    mockShowcaseFetch();
    setReducedMotion(true);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    setReducedMotion(false);
  });

  it("renders all eight chapters as landmarked sections with real anchor ids", async () => {
    const { container } = renderHomepage();
    await waitFor(
      () => expect(container.querySelector("#record")).not.toBeNull(),
      NARRATIVE_TIMEOUT,
    );

    for (const chapter of HOMEPAGE_CHAPTERS) {
      const section = container.querySelector(`#${chapter.id}`);
      expect(section, `chapter ${chapter.number} (#${chapter.id}) must exist`).not.toBeNull();
      expect(section!.tagName).toBe("SECTION");
      // Labelled by its own heading, so the section is announced by name.
      expect(section!.getAttribute("aria-labelledby")).toBe(`${chapter.id}-heading`);
    }
  });

  it("gives every chapter an h2 carrying its statement, and prints its question and provenance", async () => {
    renderHomepage();
    await waitFor(
      () => expect(screen.getByRole("heading", { level: 2, name: HOMEPAGE_CHAPTERS[7].statement })).toBeInTheDocument(),
      NARRATIVE_TIMEOUT,
    );

    for (const chapter of HOMEPAGE_CHAPTERS) {
      expect(
        screen.getByRole("heading", { level: 2, name: chapter.statement }),
        `chapter ${chapter.number} heading`,
      ).toBeInTheDocument();
      expect(screen.getByText(chapter.question), `chapter ${chapter.number} question`).toBeInTheDocument();
      expect(
        screen.getByText(new RegExp(chapter.source.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))),
        `chapter ${chapter.number} provenance`,
      ).toBeInTheDocument();
    }
  });

  it("exposes the chapter index as real in-page anchor navigation", async () => {
    renderHomepage();
    const index = await waitFor(() => screen.getByRole("navigation", { name: "Chapter index" }), NARRATIVE_TIMEOUT);

    for (const chapter of HOMEPAGE_CHAPTERS) {
      const link = within(index).getByRole("link", { name: new RegExp(`${chapter.number}\\s*${chapter.title}`) });
      expect(link).toHaveAttribute("href", `#${chapter.id}`);
    }
  });

  it("keeps every chapter's content in normal flow under reduced motion, with nothing gated on scrolling", async () => {
    renderHomepage();

    // Chapter 05's claim, chapter 06's boundary and chapter 07's recovery
    // contrast must all be present without any scroll: nothing is deferred
    // behind an animation that reduced motion would otherwise skip past.
    //
    // The window is deliberately large. jsdom has no SSR, so the homepage's
    // eleven next/dynamic chapter bodies each resolve as a client import()
    // plus a react-query pass, and in the full 59-file release suite (single
    // worker, saturated event loop, ~140s of jsdom environment time, GC
    // pressure) the slowest body can take far longer to evaluate than in an
    // isolated run. This is test-environment module-resolution latency, not
    // animation gating -- a DOM dump under reduced motion shows every string
    // below already rendered, with no loading/error fallback. The combined
    // waitFor retries until ALL four are present, so it resolves as soon as
    // the last chapter mounts and never masks a genuinely missing string.
    await waitFor(() => {
      expect(screen.getByText("Claim", { exact: true })).toBeInTheDocument();
      expect(screen.getByText(/human authority boundary/i)).toBeInTheDocument();
      expect(screen.getAllByText("Recovery verification").length).toBeGreaterThan(0);
      expect(screen.getAllByText("Action decision").length).toBeGreaterThan(0);
    }, { timeout: 60_000 });
    // Vitest's own per-test budget must exceed the RTL polling window above,
    // or the runner kills the test before `waitFor` can report what is
    // actually missing.
  }, 90_000);

  it("describes the investigation field in text, so its meaning never depends on the graphic", async () => {
    renderHomepage();
    const fields = await waitFor(() => screen.getAllByRole("img", { name: /investigation field/i }), NARRATIVE_TIMEOUT);
    expect(fields.length).toBeGreaterThan(0);
    for (const field of fields) {
      expect(field).toHaveAccessibleDescription(/evidence depth|observations enter/i);
    }
  });

  it("points its primary calls to action at real routes, never a demo modal", async () => {
    renderHomepage();
    await waitFor(
      () => expect(screen.getAllByRole("button", { name: /Replay REAL-INC-003/i }).length).toBeGreaterThan(0),
      NARRATIVE_TIMEOUT,
    );

    for (const cta of screen.getAllByRole("button", { name: /Replay REAL-INC-003/i })) {
      expect(cta).toHaveAttribute("href", "/incidents/REAL-INC-003");
    }

    const evidenceGraphLink = await screen.findByRole(
      "button",
      { name: /Open this claim in the Evidence Graph/i },
      NARRATIVE_TIMEOUT,
    );
    expect(evidenceGraphLink).toHaveAttribute(
      "href",
      "/incidents/REAL-INC-005?view=evidence-graph&claim=failure_mechanism",
    );
  });
});
