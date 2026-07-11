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

  it(
    "calls notFound() in production -- unreachable regardless of navigation linking",
    async () => {
      vi.stubEnv("NODE_ENV", "production");
      const { default: FoundationPage } = await import("@/app/foundation/page");
      expect(() => renderWithQueryClient(<FoundationPage />)).toThrow();
      // React retries a throwing render internally; what matters is that
      // notFound() fired at all (never zero times) and the real showcase
      // content never rendered -- not the exact retry count.
      expect(notFoundMock).toHaveBeenCalled();
    },
    // `vi.resetModules()` above forces a cold re-import of the entire
    // Foundation gallery's module graph (every design-system primitive it
    // showcases). Under full-suite parallel execution that cold import can
    // exceed the default 5000ms test timeout; Vitest does not cancel the
    // abandoned promise on timeout, so a too-short timeout here previously
    // let this test's own continuation render into the DOM well after the
    // test had already "failed," polluting whichever test ran next. This
    // raises the ceiling to match the real cost of the work rather than
    // papering over it with a sleep or a weaker assertion.
    20_000,
  );

  it(
    "renders the real showcase content outside production (development/test)",
    async () => {
      vi.stubEnv("NODE_ENV", "test");
      const { default: FoundationPage } = await import("@/app/foundation/page");
      renderWithQueryClient(<FoundationPage />);
      expect(notFoundMock).not.toHaveBeenCalled();
      expect(screen.getByText("Foundation")).toBeInTheDocument();
    },
    20_000,
  );
});
