import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChaosLab, PREPARED } from "@/components/experiments/chaos-lab";
import { buildIndex } from "../../scripts/sync-experiments.mjs";
import { ExperimentLibrary } from "@/components/experiments/experiment-library";
import { ExperimentWorkspace } from "@/components/experiments/experiment-workspace";
import { serveExperiments } from "./fixtures";

const show = (node: React.ReactNode) =>
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{node}</QueryClientProvider>);

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("experiment workspace", () => {
  const id = "sim-dependency-failure-payment-high-120-11";

  it("labels simulated data and loads ground truth only when asked", async () => {
    const requested = serveExperiments();
    show(<ExperimentWorkspace experimentId={id} />);
    expect(await screen.findByText(/SIMULATED: generated telemetry/)).toBeInTheDocument();
    expect(requested.some((p) => p.includes("ground_truth"))).toBe(false);
    expect(requested.every((p) => p.startsWith("/experiments/"))).toBe(true);
    await userEvent.click(screen.getByRole("button", { name: "Reveal ground truth" }));
    expect(await screen.findByRole("region", { name: "Ground truth" })).toHaveTextContent("payment-service");
  });

  it("shows each claim with the calls behind it", async () => {
    serveExperiments();
    show(<ExperimentWorkspace experimentId={id} />);
    await userEvent.click(await screen.findByRole("tab", { name: "Investigation" }));
    await userEvent.selectOptions(await screen.findByLabelText("Recorded run"), "groq-routed-2");
    const claims = await screen.findByRole("region", { name: "Claims" });
    await userEvent.click(within(claims).getAllByRole("button", { name: /supports: query_metrics/ })[0]);
    expect(screen.getByRole("complementary", { name: "Evidence detail" })).toHaveTextContent('"service": "checkout-service"');
    expect(screen.queryByLabelText("Your OpenAI API key")).not.toBeInTheDocument();
  });

  it("warns on a contaminated recorded run and does not invent telemetry", async () => {
    serveExperiments();
    show(<ExperimentWorkspace experimentId="legacy-real-inc-003" />);
    expect(await screen.findByText(/No time series or timestamped logs/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Investigation" }));
    expect(await screen.findByRole("note", { name: /REAL-INC-003/ })).toHaveTextContent("not an independent successful evaluation");
    expect(screen.getByText(/computed after the recorded run/)).toBeInTheDocument();
  });

  it("refuses an identifier that is not a bundle name", async () => {
    const requested = serveExperiments();
    show(<ExperimentWorkspace experimentId="../secrets" />);
    expect(await screen.findByText("This experiment did not load")).toBeInTheDocument();
    expect(requested.filter((p) => p.includes(".."))).toEqual([]);
  });
});

describe("experiment library", () => {
  it("lists origins separately", async () => {
    serveExperiments();
    show(<ExperimentLibrary />);
    expect(await screen.findByRole("button", { name: /Real, partial record \(5\)/ })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Runs, Real, partial record" })).toBeInTheDocument();
  });
});

describe("chaos lab", () => {
  it("generates in the browser, labels it, flags stale settings and resets", async () => {
    const requested = serveExperiments();
    render(<ChaosLab />);
    await userEvent.click(screen.getByRole("button", { name: "Generate telemetry" }));
    expect(screen.getByText(/SIMULATED: generated telemetry/)).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText(/^Scenario/), "network_latency");
    expect(screen.getByText(/The settings changed/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(screen.queryByText(/SIMULATED: generated telemetry/)).not.toBeInTheDocument();
    expect(requested).toEqual([]);
  });

  it("links only to experiments that are published", async () => {
    const published = buildIndex().map((entry) => entry.id);
    expect(published).toEqual(expect.arrayContaining(PREPARED));
    render(<ChaosLab />);
    await userEvent.click(screen.getByRole("button", { name: "Generate telemetry" }));
    expect(screen.getByRole("link", { name: "Open them in the debugger" })).toHaveAttribute(
      "href", "/experiments/sim-dependency-failure-payment-high-120-11",
    );
  });
});
