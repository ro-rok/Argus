import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MobileNavigation } from "@/components/navigation/mobile-navigation";
import { usePresentationModeStore, __resetHydrationBootstrapForTests } from "@/stores/presentation-mode";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn() }),
}));

describe("MobileNavigation", () => {
  beforeEach(() => {
    localStorage.clear();
    usePresentationModeStore.setState({ mode: "story", hasHydrated: false });
    __resetHydrationBootstrapForTests();
  });

  it("opens the navigation sheet from the trigger and exposes all primary links", async () => {
    const user = userEvent.setup();
    render(<MobileNavigation />);
    await user.click(screen.getByRole("button", { name: /open navigation menu/i }));

    const nav = await screen.findByRole("navigation", { name: "Mobile" });
    expect(nav).toHaveTextContent("Investigate");
    expect(nav).toHaveTextContent("Incidents");
    expect(nav).toHaveTextContent("Lab");
  });

  it("has an accessible dialog title", async () => {
    const user = userEvent.setup();
    render(<MobileNavigation />);
    await user.click(screen.getByRole("button", { name: /open navigation menu/i }));
    expect(await screen.findByText("ARGUS")).toBeInTheDocument();
  });

  it("closes when a nav link is activated", async () => {
    const user = userEvent.setup();
    render(<MobileNavigation />);
    await user.click(screen.getByRole("button", { name: /open navigation menu/i }));
    const labLink = await screen.findByRole("link", { name: "Lab" });
    await user.click(labLink);
    await waitFor(() => {
      expect(screen.queryByRole("navigation", { name: "Mobile" })).not.toBeInTheDocument();
    });
  });
});
