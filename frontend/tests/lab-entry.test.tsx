import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";

let mockSearchParamsString = "";
const routerReplace = vi.fn();

vi.mock("next/navigation", () => ({
  usePathname: () => "/lab",
  useRouter: () => ({ replace: routerReplace }),
  useSearchParams: () => new URLSearchParams(mockSearchParamsString),
}));

vi.mock("@/components/lab/lab-overview", () => ({ LabOverview: () => <div data-testid="overview">Overview</div> }));
vi.mock("@/components/lab/lab-shell", () => ({ LabShell: () => <div data-testid="shell">Shell</div> }));

import { LabEntry } from "@/components/lab/lab-entry";

describe("LabEntry -- overview vs. technical shell routing", () => {
  beforeEach(() => {
    mockSearchParamsString = "";
    routerReplace.mockClear();
  });

  it("renders the overview when /lab has no ?tab= param at all", () => {
    render(<LabEntry />);
    expect(screen.getByTestId("overview")).toBeInTheDocument();
    expect(screen.queryByTestId("shell")).not.toBeInTheDocument();
  });

  it("renders the technical shell (with its page header) for a valid ?tab= value", () => {
    mockSearchParamsString = "tab=grounding";
    render(<LabEntry />);
    expect(screen.getByTestId("shell")).toBeInTheDocument();
    expect(screen.queryByTestId("overview")).not.toBeInTheDocument();
    expect(screen.getByText(/instrumentation surface/i)).toBeInTheDocument();
  });

  it("renders the technical shell (not the overview) for an invalid ?tab= value -- the shell's own existing fallback-to-Grounding behavior handles it, unchanged", () => {
    mockSearchParamsString = "tab=not-a-real-tab";
    render(<LabEntry />);
    expect(screen.getByTestId("shell")).toBeInTheDocument();
    expect(screen.queryByTestId("overview")).not.toBeInTheDocument();
  });

  it("renders the technical shell for every one of the five real tab values", () => {
    for (const tab of ["grounding", "models", "retrieval", "evaluation", "failure-analysis"]) {
      mockSearchParamsString = `tab=${tab}`;
      const { unmount } = render(<LabEntry />);
      expect(screen.getByTestId("shell")).toBeInTheDocument();
      unmount();
    }
  });
});
