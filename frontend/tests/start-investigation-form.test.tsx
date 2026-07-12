import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StartInvestigationForm } from "@/components/theater/start-investigation-form";
import { InvestigationApiError } from "@/lib/api/investigations";

const push = vi.fn();
const mutate = vi.fn();
let mutationState: { isPending: boolean; isError: boolean; error: unknown } = { isPending: false, isError: false, error: null };
let healthState: "checking" | "live" | "unavailable" | "unknown" | "waking" = "unknown";
let corpusResults: unknown[] = [];

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
}));

vi.mock("@/lib/hooks/use-start-investigation", () => ({
  useStartInvestigation: () => ({ mutate, ...mutationState }),
}));

vi.mock("@/lib/hooks/use-backend-health", () => ({
  useBackendHealth: () => ({ state: healthState, checkedAt: undefined }),
}));

vi.mock("@/lib/hooks/use-incident-corpus", () => ({
  useIncidentCorpus: () => ({ isLoading: false, isError: false, results: corpusResults }),
}));

function availableEntry(incidentId: string, services: string[]) {
  return {
    status: "available" as const,
    entry: {
      incidentId,
      title: `${incidentId} title`,
      subtitle: "",
      services,
      scenarioId: "scenario",
      tags: [],
      knownLimitations: [],
      argusFinalStatus: null,
      overallPass: null,
      faultClass: { available: false, reason: "n/a" },
      rootCauseComponent: { available: false, reason: "n/a" },
      symptomComponent: { available: false, reason: "n/a" },
      failureMechanism: { available: false, reason: "n/a" },
      structuralGroundingResult: { available: false, reason: "n/a" },
      semanticGroundingStatus: { available: false, reason: "n/a" },
      zeroMatchEvidenceCited: { available: false, reason: "n/a" },
      productionModel: { available: false, reason: "n/a" },
      investigationGeneration: { available: false, reason: "n/a" },
      sourceAuthority: [],
      theaterHref: `/incidents/${incidentId}`,
    },
  };
}

describe("StartInvestigationForm", () => {
  beforeEach(() => {
    push.mockReset();
    mutate.mockReset();
    mutationState = { isPending: false, isError: false, error: null };
    healthState = "unknown";
    corpusResults = [];
  });

  it("blocks submission and shows inline errors when required fields are empty", async () => {
    const user = userEvent.setup();
    render(<StartInvestigationForm />);
    await user.click(screen.getByRole("button", { name: "Start investigation" }));
    expect(screen.getByText("Alert text is required.")).toBeInTheDocument();
    expect(screen.getByText("Service is required.")).toBeInTheDocument();
    expect(mutate).not.toHaveBeenCalled();
  });

  it("submits only backend-supported fields and redirects to the canonical incident route on success", async () => {
    const user = userEvent.setup();
    mutate.mockImplementation((_payload, { onSuccess }) => onSuccess({ incident_id: "INC-NEW-1", status: "queued" }));
    render(<StartInvestigationForm />);

    await user.type(screen.getByPlaceholderText("checkout-service"), "checkout-service");
    await user.type(screen.getByPlaceholderText(/PagerDuty P1/), "5xx spike after deploy");
    await user.click(screen.getByRole("button", { name: "Start investigation" }));

    expect(mutate).toHaveBeenCalledWith(
      { alert_text: "5xx spike after deploy", service: "checkout-service", symptoms: [] },
      expect.objectContaining({ onSuccess: expect.any(Function) }),
    );
    expect(push).toHaveBeenCalledWith("/investigate/INC-NEW-1");
  });

  it("includes the optional custom incident ID only when the user provides one", async () => {
    const user = userEvent.setup();
    render(<StartInvestigationForm />);
    await user.type(screen.getByPlaceholderText("checkout-service"), "checkout-service");
    await user.type(screen.getByPlaceholderText(/PagerDuty P1/), "alert text");
    await user.click(screen.getByText("Advanced (optional)"));
    await user.type(screen.getByPlaceholderText("INC-2026-0711-01"), "INC-CUSTOM-1");
    await user.click(screen.getByRole("button", { name: "Start investigation" }));

    expect(mutate).toHaveBeenCalledWith(
      expect.objectContaining({ incident_id: "INC-CUSTOM-1" }),
      expect.anything(),
    );
  });

  it("shows a specific duplicate-incident message on a 409 conflict", () => {
    mutationState = { isPending: false, isError: true, error: new InvestigationApiError("Incident 'INC-DUP' already exists", 409) };
    render(<StartInvestigationForm />);
    expect(screen.getByText("Incident 'INC-DUP' already exists")).toBeInTheDocument();
  });

  it("shows an honest queue-unavailable message on a 503, with a related replay link when the service matches the corpus", async () => {
    const user = userEvent.setup();
    corpusResults = [availableEntry("REAL-INC-003", ["checkout-service"])];
    mutationState = { isPending: false, isError: true, error: new InvestigationApiError("Failed to enqueue investigation", 503) };
    render(<StartInvestigationForm />);
    await user.type(screen.getByPlaceholderText("checkout-service"), "checkout-service");
    expect(screen.getByText(/investigation queue could not be reached/)).toBeInTheDocument();
    expect(screen.getByText(/Explore a related accepted investigation/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "REAL-INC-003" })).toHaveAttribute("href", "/incidents/REAL-INC-003");
  });

  it("shows a distinct backend-unavailable message on a 502, with a related replay link when the service matches the corpus", async () => {
    const user = userEvent.setup();
    corpusResults = [availableEntry("REAL-INC-003", ["checkout-service"])];
    mutationState = { isPending: false, isError: true, error: new InvestigationApiError("Backend is unreachable.", 502) };
    render(<StartInvestigationForm />);
    await user.type(screen.getByPlaceholderText("checkout-service"), "checkout-service");
    expect(screen.getByText(/Live investigation service could not be reached/)).toBeInTheDocument();
    expect(screen.queryByText(/investigation queue could not be reached/)).not.toBeInTheDocument();
    expect(screen.getByText(/Explore a related accepted investigation/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "REAL-INC-003" })).toHaveAttribute("href", "/incidents/REAL-INC-003");
  });

  it("shows no related replay link when the typed service has no match in the corpus", async () => {
    const user = userEvent.setup();
    corpusResults = [availableEntry("REAL-INC-003", ["checkout-service"])];
    mutationState = { isPending: false, isError: true, error: new InvestigationApiError("Failed to enqueue investigation", 503) };
    render(<StartInvestigationForm />);
    await user.type(screen.getByPlaceholderText("checkout-service"), "totally-unrelated-service");
    expect(screen.queryByText(/Explore a related accepted investigation/)).not.toBeInTheDocument();
  });

  it("never shows a related replay link on a 409 duplicate conflict, even when the service matches the corpus", async () => {
    const user = userEvent.setup();
    corpusResults = [availableEntry("REAL-INC-003", ["checkout-service"])];
    mutationState = { isPending: false, isError: true, error: new InvestigationApiError("Incident 'INC-DUP' already exists", 409) };
    render(<StartInvestigationForm />);
    await user.type(screen.getByPlaceholderText("checkout-service"), "checkout-service");
    expect(screen.getByText("Incident 'INC-DUP' already exists")).toBeInTheDocument();
    expect(screen.queryByText(/Explore a related accepted investigation/)).not.toBeInTheDocument();
  });

  it("shows an honest cold-backend advisory banner when health is confirmed unavailable, without hiding the still-usable form", () => {
    healthState = "unavailable";
    render(<StartInvestigationForm />);
    expect(screen.getByText(/Live investigation is temporarily unavailable/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Browse accepted investigations/ })).toHaveAttribute("href", "/incidents");
    // The form stays usable: a stale health poll must never yank the form
    // out from under a user mid-submission (the actual submission attempt
    // is the authoritative check, this banner is only advisory).
    expect(screen.getByRole("button", { name: "Start investigation" })).toBeInTheDocument();
  });

  it("shows no cold-backend banner on a merely 'checking' or 'unknown' health state", () => {
    healthState = "checking";
    render(<StartInvestigationForm />);
    expect(screen.queryByText(/Live investigation is temporarily unavailable/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Start investigation" })).toBeInTheDocument();
  });
});
