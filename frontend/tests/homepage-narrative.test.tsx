import { describe, expect, it, beforeEach, afterEach, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import HomePage from "@/app/page";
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
      <HomePage />
    </QueryClientProvider>,
  );
}

/** The narrative is split across eleven `next/dynamic` chapter sections; in
 * jsdom each is a separate module resolution, so the last of them can settle
 * past RTL's default polling window under full-suite parallel execution. */
const NARRATIVE_TIMEOUT = { timeout: 12_000 };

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
    // contrast are all present on first paint -- no reveal is deferred behind
    // an animation that reduced motion would otherwise skip past.
    await waitFor(() => {
      expect(screen.getByText("Claim", { exact: true })).toBeInTheDocument();
      expect(screen.getByText(/human authority boundary/i)).toBeInTheDocument();
      expect(screen.getAllByText("Recovery verification").length).toBeGreaterThan(0);
      expect(screen.getAllByText("Action decision").length).toBeGreaterThan(0);
    }, NARRATIVE_TIMEOUT);
    // Vitest's own per-test budget must exceed the RTL polling window above,
    // or the runner kills the test before `waitFor` can report what is
    // actually missing.
  }, 25_000);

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
