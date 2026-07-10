import { describe, expect, it, vi, afterEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BackendHealthBadge } from "@/components/shell/backend-health-badge";

function renderWithQueryClient(ui: React.ReactElement) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queryClient}>{ui}</QueryClientProvider>);
}

describe("BackendHealthBadge", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("starts in a checking state without blocking render, then resolves to live", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ status: "live", checkedAt: new Date().toISOString() }),
      }),
    );

    renderWithQueryClient(<BackendHealthBadge />);
    expect(screen.getByText(/Checking/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/Live/i)).toBeInTheDocument();
    });
  });

  it("resolves to unavailable when the same-origin proxy reports unavailable", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ status: "unavailable", checkedAt: new Date().toISOString() }),
      }),
    );

    renderWithQueryClient(<BackendHealthBadge />);
    await waitFor(() => {
      expect(screen.getByText(/Unavailable/i)).toBeInTheDocument();
    });
  });

  it("resolves to unknown (not unavailable) when the browser can't even reach our own same-origin proxy", async () => {
    // Distinct from the backend-unreachable case above: there, our Next.js
    // server successfully answers with {status:"unavailable"}. Here, the
    // client-side fetch to our OWN /api/health route itself fails --
    // useBackendHealth() has no positive signal at all, so it must not
    // guess "unavailable" (that would claim more than it knows).
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("network down")));

    renderWithQueryClient(<BackendHealthBadge />);
    await waitFor(() => {
      expect(screen.getByText(/Unknown/i)).toBeInTheDocument();
    });
  });

  it("never renders a 'Waking' state -- there is no real signal that produces it", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ status: "live", checkedAt: new Date().toISOString() }),
      }),
    );
    renderWithQueryClient(<BackendHealthBadge />);
    await waitFor(() => expect(screen.getByText(/Live/i)).toBeInTheDocument());
    expect(screen.queryByText(/Waking/i)).not.toBeInTheDocument();
  });
});
