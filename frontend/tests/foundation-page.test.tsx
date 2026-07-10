import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { screen } from "@testing-library/react";
import { renderWithQueryClient } from "@/tests/test-utils";

const notFoundMock = vi.fn(() => {
  throw new Error("NEXT_NOT_FOUND");
});

vi.mock("next/navigation", () => ({
  notFound: () => notFoundMock(),
}));

describe("/foundation route exposure gating (Phase L)", () => {
  const originalEnv = process.env.NODE_ENV;

  beforeEach(() => {
    notFoundMock.mockClear();
    vi.resetModules();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: "unknown", checkedAt: "" }) }));
  });

  afterEach(() => {
    vi.stubEnv("NODE_ENV", originalEnv ?? "test");
    vi.unstubAllGlobals();
  });

  it("calls notFound() in production -- unreachable regardless of navigation linking", async () => {
    vi.stubEnv("NODE_ENV", "production");
    const { default: FoundationPage } = await import("@/app/foundation/page");
    expect(() => renderWithQueryClient(<FoundationPage />)).toThrow();
    // React retries a throwing render internally; what matters is that
    // notFound() fired at all (never zero times) and the real showcase
    // content never rendered -- not the exact retry count.
    expect(notFoundMock).toHaveBeenCalled();
  });

  it("renders the real showcase content outside production (development/test)", async () => {
    vi.stubEnv("NODE_ENV", "test");
    const { default: FoundationPage } = await import("@/app/foundation/page");
    renderWithQueryClient(<FoundationPage />);
    expect(notFoundMock).not.toHaveBeenCalled();
    expect(screen.getByText("Foundation")).toBeInTheDocument();
  });
});
