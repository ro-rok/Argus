export type BackendHealthResponse = {
  status: "live" | "unavailable" | "unknown";
  checkedAt: string;
};

/** Always calls the SAME-ORIGIN Next.js proxy (app/api/health/route.ts),
 * never the backend directly -- see that route's module docstring for the
 * CORS reasoning. */
export async function fetchBackendHealth(): Promise<BackendHealthResponse> {
  const response = await fetch("/api/health", { cache: "no-store" });
  if (!response.ok) {
    return { status: "unavailable", checkedAt: new Date().toISOString() };
  }
  return (await response.json()) as BackendHealthResponse;
}
