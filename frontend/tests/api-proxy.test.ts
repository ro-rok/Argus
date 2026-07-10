import { afterEach, describe, expect, it, vi } from "vitest";
import { proxyJson, proxySse } from "@/lib/api/proxy";

describe("proxyJson", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("relays the backend's exact status code and body verbatim, never inventing a success", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "Incident not found" }), { status: 404 })),
    );
    const response = await proxyJson("/incidents/does-not-exist", { method: "GET" });
    expect(response.status).toBe(404);
    expect(await response.json()).toEqual({ detail: "Incident not found" });
  });

  it("returns 502 (never a fabricated 200) when the backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
    const response = await proxyJson("/incidents", { method: "GET" });
    expect(response.status).toBe(502);
  });

  it("forwards the JSON body for a POST request", async () => {
    const fetchSpy = vi.fn().mockResolvedValue(new Response(JSON.stringify({ ok: true }), { status: 200 }));
    vi.stubGlobal("fetch", fetchSpy);
    await proxyJson("/alerts/ingest", { method: "POST", body: { alert_text: "P1", service: "checkout-service", symptoms: [] } });
    const [, init] = fetchSpy.mock.calls[0];
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual({ alert_text: "P1", service: "checkout-service", symptoms: [] });
  });
});

describe("proxySse", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("forwards the Last-Event-ID header and after_sequence query param to the backend", async () => {
    const fetchSpy = vi.fn().mockResolvedValue(new Response("", { status: 200, headers: { "content-type": "text/event-stream" } }));
    vi.stubGlobal("fetch", fetchSpy);

    const request = new Request("http://localhost/api/argus/incidents/inc-1/events?after_sequence=5", {
      headers: { "last-event-id": "5" },
    });
    await proxySse("/incidents/inc-1/events", request);

    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toContain("after_sequence=5");
    expect(init.headers["last-event-id"]).toBe("5");
  });

  it("returns 502 (never a fake stream) when the backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
    const request = new Request("http://localhost/api/argus/incidents/inc-1/events");
    const response = await proxySse("/incidents/inc-1/events", request);
    expect(response.status).toBe(502);
  });
});
