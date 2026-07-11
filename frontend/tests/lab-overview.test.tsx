import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";

function mockReducedMotion(matches = false) {
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches: query.includes("prefers-reduced-motion") ? matches : false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }));
}

import { LabOverview } from "@/components/lab/lab-overview";

describe("LabOverview", () => {
  beforeEach(() => mockReducedMotion());

  it("renders exactly five section cards, each linking to the correct existing ?tab= value", () => {
    render(<LabOverview />);
    const links = screen.getAllByRole("link");
    expect(links).toHaveLength(5);

    const hrefsByLabel = links.map((link) => link.getAttribute("href"));
    expect(hrefsByLabel).toEqual([
      "/lab?tab=grounding",
      "/lab?tab=models",
      "/lab?tab=retrieval",
      "/lab?tab=evaluation",
      "/lab?tab=failure-analysis",
    ]);
  });

  it("does not render any tab/tablist semantics -- it is an entry surface, not a sixth Overview tab", () => {
    render(<LabOverview />);
    expect(screen.queryByRole("tablist")).not.toBeInTheDocument();
    expect(screen.queryByRole("tab")).not.toBeInTheDocument();
  });

  it("shows the real question/purpose copy for each section", () => {
    render(<LabOverview />);
    expect(screen.getByText("When is a citation actually evidence?")).toBeInTheDocument();
    expect(screen.getByText("Same evidence. Different behavior.")).toBeInTheDocument();
    expect(screen.getByText("Why hybrid retrieval survived evaluation.")).toBeInTheDocument();
    expect(screen.getByText("How ARGUS measures correctness.")).toBeInTheDocument();
    expect(screen.getByText("When plausible context becomes the wrong answer.")).toBeInTheDocument();
  });

  it("has a valid heading hierarchy: one h1, followed by five h2 section headings", () => {
    render(<LabOverview />);
    const h1s = screen.getAllByRole("heading", { level: 1 });
    const h2s = screen.getAllByRole("heading", { level: 2 });
    expect(h1s).toHaveLength(1);
    expect(h2s).toHaveLength(5);
  });

  it("every card is keyboard accessible (a real, focusable <a>, tabbable in document order)", () => {
    render(<LabOverview />);
    const links = screen.getAllByRole("link");
    for (const link of links) {
      expect(link.tagName).toBe("A");
      expect(link).not.toHaveAttribute("tabindex", "-1");
      link.focus();
      expect(link).toHaveFocus();
    }
  });

  it("respects reduced motion (renders without throwing when prefers-reduced-motion is set)", () => {
    mockReducedMotion(true);
    expect(() => render(<LabOverview />)).not.toThrow();
    expect(screen.getAllByRole("link")).toHaveLength(5);
  });
});
