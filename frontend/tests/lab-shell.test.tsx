import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

const routerReplace = vi.fn();
let mockSearchParamsString = "";

vi.mock("next/navigation", () => ({
  usePathname: () => "/lab",
  useRouter: () => ({ replace: routerReplace }),
  useSearchParams: () => new URLSearchParams(mockSearchParamsString),
}));

vi.mock("@/components/lab/grounding-tab", () => ({ GroundingTab: () => <div data-testid="panel-grounding">Grounding panel</div> }));
vi.mock("@/components/lab/models-tab", () => ({ ModelsTab: () => <div data-testid="panel-models">Models panel</div> }));
vi.mock("@/components/lab/retrieval-tab", () => ({ RetrievalTab: () => <div data-testid="panel-retrieval">Retrieval panel</div> }));
vi.mock("@/components/lab/evaluation-tab", () => ({ EvaluationTab: () => <div data-testid="panel-evaluation">Evaluation panel</div> }));
vi.mock("@/components/lab/failure-analysis-tab", () => ({ FailureAnalysisTab: () => <div data-testid="panel-failure-analysis">Failure Analysis panel</div> }));

import { LabShell } from "@/components/lab/lab-shell";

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

describe("LabShell", () => {
  beforeEach(() => {
    mockSearchParamsString = "";
    routerReplace.mockClear();
    mockReducedMotion();
  });

  it("renders exactly five tabs with correct roles", () => {
    render(<LabShell />);
    const tablist = screen.getByRole("tablist", { name: /argus lab sections/i });
    const tabs = screen.getAllByRole("tab");
    expect(tabs).toHaveLength(5);
    expect(tablist).toBeInTheDocument();
    expect(tabs.map((tab) => tab.textContent)).toEqual(["Grounding", "Models", "Retrieval", "Evaluation", "Failure Analysis"]);
  });

  it("defaults to the Grounding tab when no ?tab= is present", () => {
    render(<LabShell />);
    expect(screen.getByRole("tab", { name: "Grounding" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("panel-grounding")).toBeInTheDocument();
  });

  it("restores the tab selected via URL state", () => {
    mockSearchParamsString = "tab=models";
    render(<LabShell />);
    expect(screen.getByRole("tab", { name: "Models" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("panel-models")).toBeInTheDocument();
  });

  it("fails gracefully to the default tab for an invalid ?tab= value", () => {
    mockSearchParamsString = "tab=not-a-real-tab";
    render(<LabShell />);
    expect(screen.getByRole("tab", { name: "Grounding" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("panel-grounding")).toBeInTheDocument();
  });

  it("clicking a tab calls router.replace with the correct ?tab= query", async () => {
    const user = userEvent.setup();
    render(<LabShell />);
    await user.click(screen.getByRole("tab", { name: "Retrieval" }));
    expect(routerReplace).toHaveBeenCalledWith("/lab?tab=retrieval", { scroll: false });
  });

  it("each tab has a correctly linked tabpanel (aria-controls / aria-labelledby)", () => {
    render(<LabShell />);
    const groundingTab = screen.getByRole("tab", { name: "Grounding" });
    const panel = screen.getByRole("tabpanel");
    expect(groundingTab.getAttribute("aria-controls")).toBe(panel.getAttribute("id"));
    expect(panel.getAttribute("aria-labelledby")).toBe(groundingTab.getAttribute("id"));
  });

  it("supports keyboard navigation: ArrowRight moves focus and selection to the next tab", async () => {
    const user = userEvent.setup();
    render(<LabShell />);
    const groundingTab = screen.getByRole("tab", { name: "Grounding" });
    groundingTab.focus();
    await user.keyboard("{ArrowRight}");
    expect(routerReplace).toHaveBeenCalledWith("/lab?tab=models", { scroll: false });
  });

  it("supports Home/End keyboard navigation to jump to first/last tab", async () => {
    const user = userEvent.setup();
    render(<LabShell />);
    const modelsTab = screen.getByRole("tab", { name: "Models" });
    modelsTab.focus();
    await user.keyboard("{End}");
    expect(routerReplace).toHaveBeenCalledWith("/lab?tab=failure-analysis", { scroll: false });
  });

  it("only the active tab is tabbable (roving tabindex)", () => {
    render(<LabShell />);
    const tabs = screen.getAllByRole("tab");
    const active = tabs.filter((tab) => tab.getAttribute("tabindex") === "0");
    expect(active).toHaveLength(1);
    expect(active[0]).toHaveTextContent("Grounding");
  });
});
