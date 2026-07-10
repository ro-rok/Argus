import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { EvidenceCard } from "@/components/evidence/evidence-card";

describe("EvidenceCard -- Data Integrity Law", () => {
  it("renders a real observed metric value with its unit", () => {
    render(
      <EvidenceCard
        kind="tool_observation"
        evidenceId="OBS-05"
        toolName="query_metrics"
        subject="payment-service · latency"
        status="observed"
        value={1358}
        unit="ms"
      />,
    );
    expect(screen.getByText("1,358")).toBeInTheDocument();
    expect(screen.getByText("ms")).toBeInTheDocument();
  });

  it("never fabricates a value when the tool observation failed -- shows the honest reason instead", () => {
    render(
      <EvidenceCard
        kind="tool_observation"
        evidenceId="OBS-02"
        toolName="query_metrics"
        subject="cache hit rate"
        status="insufficient"
        value={null}
        unavailableReason="Provider does not support metric semantic"
      />,
    );
    expect(screen.getByText("Provider does not support metric semantic")).toBeInTheDocument();
    expect(screen.queryByText(/^\d/)).not.toBeInTheDocument();
  });

  it("renders retrieved context with its metadata rows", () => {
    render(
      <EvidenceCard
        kind="retrieved_context"
        evidenceId="DOC-03"
        title="Payment Dependency Timeout Handling"
        status="retrieved"
        metadata={[{ label: "hybrid rank", value: "#1" }]}
      />,
    );
    expect(screen.getByText("Payment Dependency Timeout Handling")).toBeInTheDocument();
    expect(screen.getByText("#1")).toBeInTheDocument();
  });

  it("shows the evidence ID and kind label exactly as given, never inventing an ID format", () => {
    render(
      <EvidenceCard
        kind="tool_observation"
        evidenceId="OBS-05"
        toolName="query_metrics"
        subject="payment-service"
        status="observed"
        value={12}
      />,
    );
    expect(screen.getByText("OBS-05")).toBeInTheDocument();
    expect(screen.getByText("Tool observation")).toBeInTheDocument();
  });
});
