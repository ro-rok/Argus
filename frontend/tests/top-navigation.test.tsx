import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { screen, within } from "@testing-library/react";
import { MobileTabBar } from "@/components/navigation/mobile-tab-bar";
import { TopNavigation } from "@/components/navigation/top-navigation";
import { PRIMARY_NAV_ITEMS } from "@/components/navigation/nav-config";
import { usePresentationModeStore, __resetHydrationBootstrapForTests } from "@/stores/presentation-mode";
import { renderWithQueryClient } from "@/tests/test-utils";

vi.mock("next/navigation", () => ({
  usePathname: () => "/incidents",
  useRouter: () => ({ push: vi.fn() }),
}));

describe("TopNavigation", () => {
  beforeEach(() => {
    localStorage.clear();
    usePresentationModeStore.setState({ mode: "story", hasHydrated: false });
    __resetHydrationBootstrapForTests();
    // TopNavigation renders BackendHealthBadge, which fires a real fetch();
    // stub it so these navigation-focused tests don't depend on network.
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: "unknown", checkedAt: "" }) }));
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders every canonical primary nav item", () => {
    renderWithQueryClient(<TopNavigation />);
    const nav = screen.getByRole("navigation", { name: "Primary" });
    for (const item of PRIMARY_NAV_ITEMS) {
      expect(nav).toHaveTextContent(item.label);
    }
  });

  it("marks the active route with aria-current=page", () => {
    renderWithQueryClient(<TopNavigation />);
    const incidentsLink = screen.getByRole("link", { name: "Incidents" });
    expect(incidentsLink).toHaveAttribute("aria-current", "page");
    const labLink = screen.getByRole("link", { name: "Lab" });
    expect(labLink).not.toHaveAttribute("aria-current");
  });

  it("renders the wordmark linking home", () => {
    renderWithQueryClient(<TopNavigation />);
    expect(screen.getByRole("link", { name: "ARGUS" })).toHaveAttribute("href", "/");
  });

  it("renders a visible Start Investigation call to action", () => {
    renderWithQueryClient(<TopNavigation />);
    // Rendered as a Base UI Button with `render={<Link .../>}` and
    // `nativeButton={false}` (an anchor acting as a button, not a native
    // <button>) -- Base UI reports this as role="button", not "link".
    const cta = screen.getAllByRole("button", { name: /start investigation/i });
    expect(cta.length).toBeGreaterThan(0);
    expect(cta[0]).toHaveAttribute("href", "/investigate");
  });

  it("offers a light and dark theme switch", () => {
    renderWithQueryClient(<TopNavigation />);
    expect(screen.getByRole("button", { name: "Light theme" })).toHaveAttribute("aria-pressed", "false");
  });
});

describe("MobileTabBar", () => {
  it("links the main destinations, marks the current one, and holds the menu trigger", () => {
    renderWithQueryClient(<MobileTabBar />);
    const bar = within(screen.getByRole("navigation", { name: "Quick links" }));
    expect(bar.getByRole("link", { name: "Home" })).not.toHaveAttribute("aria-current");
    expect(bar.getByRole("link", { name: "Incidents" })).toHaveAttribute("aria-current", "page");
    expect(bar.getByRole("button", { name: /open navigation menu/i })).toBeInTheDocument();
  });
});
