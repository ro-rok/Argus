import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

const routerReplace = vi.fn();
let mockSearchParamsString = "";

vi.mock("next/navigation", () => ({
  usePathname: () => "/incidents",
  useRouter: () => ({ replace: routerReplace }),
  useSearchParams: () => new URLSearchParams(mockSearchParamsString),
}));

vi.mock("@/components/incidents/all-incidents-view", () => ({ AllIncidentsView: () => <div data-testid="panel-all">All Incidents panel</div> }));
vi.mock("@/components/incidents/engineering-evolution-view", () => ({ EngineeringEvolutionView: () => <div data-testid="panel-engineering-evolution">Engineering Evolution panel</div> }));
vi.mock("@/components/incidents/fault-classes-view", () => ({ FaultClassesView: () => <div data-testid="panel-fault-classes">Fault Classes panel</div> }));

import { IncidentsCorpusShell } from "@/components/incidents/incidents-corpus-shell";

function mockReducedMotion() {
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches: query.includes("prefers-reduced-motion"),
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }));
}

describe("IncidentsCorpusShell", () => {
  beforeEach(() => {
    mockSearchParamsString = "";
    routerReplace.mockClear();
    mockReducedMotion();
  });

  it("renders exactly three views with correct roles and labels", () => {
    render(<IncidentsCorpusShell />);
    const tablist = screen.getByRole("tablist", { name: /incident corpus views/i });
    const tabs = screen.getAllByRole("tab");
    expect(tablist).toBeInTheDocument();
    expect(tabs).toHaveLength(3);
    expect(tabs.map((tab) => tab.textContent)).toEqual(["All Incidents", "Engineering Evolution", "Fault Classes"]);
  });

  it("defaults to All Incidents when no ?view= is present", () => {
    render(<IncidentsCorpusShell />);
    expect(screen.getByRole("tab", { name: "All Incidents" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("panel-all")).toBeInTheDocument();
  });

  it("shows All Incidents for ?view=all explicitly", () => {
    mockSearchParamsString = "view=all";
    render(<IncidentsCorpusShell />);
    expect(screen.getByRole("tab", { name: "All Incidents" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("panel-all")).toBeInTheDocument();
  });

  it("shows Engineering Evolution for ?view=engineering-evolution", () => {
    mockSearchParamsString = "view=engineering-evolution";
    render(<IncidentsCorpusShell />);
    expect(screen.getByRole("tab", { name: "Engineering Evolution" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("panel-engineering-evolution")).toBeInTheDocument();
  });

  it("shows Fault Classes for ?view=fault-classes", () => {
    mockSearchParamsString = "view=fault-classes";
    render(<IncidentsCorpusShell />);
    expect(screen.getByRole("tab", { name: "Fault Classes" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("panel-fault-classes")).toBeInTheDocument();
  });

  it("fails gracefully to All Incidents for an invalid ?view= value", () => {
    mockSearchParamsString = "view=not-a-real-view";
    render(<IncidentsCorpusShell />);
    expect(screen.getByRole("tab", { name: "All Incidents" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("panel-all")).toBeInTheDocument();
  });

  it("clicking a tab calls router.replace with the correct ?view= query", async () => {
    const user = userEvent.setup();
    render(<IncidentsCorpusShell />);
    await user.click(screen.getByRole("tab", { name: "Fault Classes" }));
    expect(routerReplace).toHaveBeenCalledWith("/incidents?view=fault-classes", { scroll: false });
  });

  it("clicking back to All Incidents removes the ?view= query entirely rather than writing view=all", async () => {
    mockSearchParamsString = "view=fault-classes";
    const user = userEvent.setup();
    render(<IncidentsCorpusShell />);
    await user.click(screen.getByRole("tab", { name: "All Incidents" }));
    expect(routerReplace).toHaveBeenCalledWith("/incidents", { scroll: false });
  });

  it("each tab has a correctly linked tabpanel (aria-controls / aria-labelledby)", () => {
    render(<IncidentsCorpusShell />);
    const allTab = screen.getByRole("tab", { name: "All Incidents" });
    const panel = screen.getByRole("tabpanel");
    expect(allTab.getAttribute("aria-controls")).toBe(panel.getAttribute("id"));
    expect(panel.getAttribute("aria-labelledby")).toBe(allTab.getAttribute("id"));
  });

  it("supports keyboard navigation: ArrowRight moves focus and selection to the next tab", async () => {
    const user = userEvent.setup();
    render(<IncidentsCorpusShell />);
    const allTab = screen.getByRole("tab", { name: "All Incidents" });
    allTab.focus();
    await user.keyboard("{ArrowRight}");
    expect(routerReplace).toHaveBeenCalledWith("/incidents?view=engineering-evolution", { scroll: false });
  });

  it("only the active tab is tabbable (roving tabindex)", () => {
    render(<IncidentsCorpusShell />);
    const tabs = screen.getAllByRole("tab");
    const active = tabs.filter((tab) => tab.getAttribute("tabindex") === "0");
    expect(active).toHaveLength(1);
    expect(active[0]).toHaveTextContent("All Incidents");
  });
});
