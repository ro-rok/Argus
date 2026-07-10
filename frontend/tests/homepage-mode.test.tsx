import { describe, expect, it, beforeEach, afterEach, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import { renderWithQueryClient } from "./test-utils";
import { HeadlineMetricsSection } from "@/components/homepage/headline-metrics-section";
import { mockShowcaseFetch } from "./homepage-fixtures";
import { usePresentationModeStore } from "@/stores/presentation-mode";

describe("Homepage Story vs Engineering mode", () => {
  beforeEach(() => {
    mockShowcaseFetch();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    usePresentationModeStore.setState({ mode: "story", hasHydrated: false });
  });

  it("hides source provenance in Story mode", async () => {
    usePresentationModeStore.setState({ mode: "story", hasHydrated: true });
    renderWithQueryClient(<HeadlineMetricsSection />);

    await waitFor(() => expect(screen.getByText("5")).toBeInTheDocument());
    expect(screen.queryByText("source")).not.toBeInTheDocument();
  });

  it("reveals source provenance in Engineering mode without changing the real underlying values", async () => {
    usePresentationModeStore.setState({ mode: "engineering", hasHydrated: true });
    renderWithQueryClient(<HeadlineMetricsSection />);

    await waitFor(() => expect(screen.getByText("5")).toBeInTheDocument());
    expect(screen.getAllByText("source").length).toBeGreaterThan(0);
    // Same real, artifact-derived values as Story mode -- both modes read
    // identical underlying data, per Phase N.
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByText("0 / 19")).toBeInTheDocument();
  });
});
