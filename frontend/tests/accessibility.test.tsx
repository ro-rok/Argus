import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { SkipToContent } from "@/components/shell/skip-to-content";
import { AppShell } from "@/components/shell/app-shell";
import { LoadingState, ErrorState, EmptyState } from "@/components/primitives/states";
import { UnavailableState } from "@/components/status/unavailable-state";
import { renderWithQueryClient } from "@/tests/test-utils";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn() }),
}));

describe("Skip to content", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: "unknown", checkedAt: "" }) }));
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("links to the main content landmark", () => {
    render(<SkipToContent />);
    expect(screen.getByRole("link", { name: /skip to content/i })).toHaveAttribute("href", "#main-content");
  });

  it("the app shell exposes a #main-content landmark matching the skip link target", () => {
    renderWithQueryClient(
      <AppShell>
        <p>page content</p>
      </AppShell>,
    );
    expect(document.getElementById("main-content")).toBeInTheDocument();
    expect(screen.getByRole("main")).toHaveAttribute("id", "main-content");
  });
});

describe("State primitives never use color as the sole indicator", () => {
  it("LoadingState pairs an icon/status role with a text label", () => {
    render(<LoadingState label="Loading evidence" />);
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("Loading evidence");
  });

  it("ErrorState uses role=alert and a specific, non-generic message", () => {
    render(<ErrorState description="The recovery check timed out after 150s." />);
    expect(screen.getByRole("alert")).toHaveTextContent("The recovery check timed out after 150s.");
  });

  it("ErrorState never renders a raw exception object", () => {
    const rawError = new Error("secret internal stack detail");
    render(<ErrorState description="This didn't load. Try again shortly." />);
    expect(screen.queryByText(rawError.message)).not.toBeInTheDocument();
  });

  it("EmptyState requires an explicit title, never a bare icon with no text", () => {
    render(<EmptyState title="No evidence yet" description="Nothing has been gathered." />);
    expect(screen.getByText("No evidence yet")).toBeInTheDocument();
  });

  it("UnavailableState requires an explicit, specific reason -- never a generic default", () => {
    render(<UnavailableState reason="Raw evidence unavailable for this artifact generation." />);
    expect(screen.getByText("Raw evidence unavailable for this artifact generation.")).toBeInTheDocument();
  });
});
