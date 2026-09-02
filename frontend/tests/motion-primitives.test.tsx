import { describe, expect, it, vi, afterEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { FadeInNewData, ResolveStatusBadge, RevealMetadata, StatusPulseDot } from "@/components/motion/primitives";

function mockReducedMotion(matches: boolean) {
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

describe("Motion primitives respect prefers-reduced-motion", () => {
  afterEach(() => {
    mockReducedMotion(false);
  });

  it("FadeInNewData still renders its content when reduced motion is preferred", () => {
    mockReducedMotion(true);
    render(<FadeInNewData>Evidence arrived</FadeInNewData>);
    expect(screen.getByText("Evidence arrived")).toBeInTheDocument();
  });

  it("RevealMetadata still renders its content when reduced motion is preferred", () => {
    mockReducedMotion(true);
    render(<RevealMetadata>REAL-INC-005 · FAILURE ANALYSIS</RevealMetadata>);
    expect(screen.getByText("REAL-INC-005 · FAILURE ANALYSIS")).toBeInTheDocument();
  });

  it("allows responsive display utilities on a status badge wrapper to take effect", () => {
    const { container } = render(<ResolveStatusBadge className="hidden lg:inline-flex">Backend Unavailable</ResolveStatusBadge>);
    expect(container.firstElementChild).not.toHaveStyle({ display: "inline-flex" });
  });

  it("StatusPulseDot never pulses (renders a plain static dot) when reduced motion is preferred, even while active", () => {
    mockReducedMotion(true);
    const { container } = render(<StatusPulseDot active className="test-dot" />);
    // Reduced motion -> plain <span>, no nested pulsing motion.span animation node.
    expect(container.querySelectorAll("span").length).toBe(1);
  });

  it("StatusPulseDot only animates when active is true, never when idle/false", () => {
    const { container } = render(<StatusPulseDot active={false} className="test-dot" />);
    expect(container.querySelectorAll("span").length).toBe(1);
  });
});
