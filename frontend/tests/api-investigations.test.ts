import { afterEach, describe, expect, it, vi } from "vitest";
import { approveIncident, getIncident, InvestigationApiError, listIncidents, startInvestigation } from "@/lib/api/investigations";

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}

describe("investigation API layer", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("listIncidents calls the same-origin proxy path, never the backend origin directly", async () => {
    const fetchSpy = vi.fn().mockResolvedValue(jsonResponse([]));
    vi.stubGlobal("fetch", fetchSpy);
    await listIncidents();
    expect(fetchSpy).toHaveBeenCalledWith("/api/argus/incidents", expect.anything());
  });

  it("getIncident returns the parsed record on success", async () => {
    const record = { incident_id: "inc-1", service: "checkout-service" };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(record)));
    await expect(getIncident("inc-1")).resolves.toEqual(record);
  });

  it("surfaces a real backend 404 as a typed InvestigationApiError with the backend's own detail message, never a generic message", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ detail: "Incident not found" }, 404)));
    await expect(getIncident("does-not-exist")).rejects.toMatchObject({
      name: "InvestigationApiError",
      status: 404,
      message: "Incident not found",
    });
  });

  it("surfaces a network failure as a typed error rather than throwing an unhandled exception", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("network error")),
    );
    await expect(getIncident("inc-1")).rejects.toBeInstanceOf(InvestigationApiError);
  });

  it("startInvestigation posts to the alert-ingest proxy with a JSON body", async () => {
    const fetchSpy = vi.fn().mockResolvedValue(jsonResponse({ incident_id: "inc-1", status: "queued" }));
    vi.stubGlobal("fetch", fetchSpy);
    await startInvestigation({ alert_text: "P1", service: "checkout-service", symptoms: [] });
    const [path, init] = fetchSpy.mock.calls[0];
    expect(path).toBe("/api/argus/alerts/ingest");
    expect(JSON.parse(init.body)).toEqual({ alert_text: "P1", service: "checkout-service", symptoms: [] });
  });

  it("approveIncident posts decision/reason to the approve proxy for the exact incident id", async () => {
    const fetchSpy = vi.fn().mockResolvedValue(jsonResponse({ incident_id: "inc-1", status: "completed" }));
    vi.stubGlobal("fetch", fetchSpy);
    await approveIncident("inc-1", "approved", "looks safe");
    const [path, init] = fetchSpy.mock.calls[0];
    expect(path).toBe("/api/argus/incidents/inc-1/approve");
    expect(JSON.parse(init.body)).toEqual({ decision: "approved", reason: "looks safe" });
  });
});
