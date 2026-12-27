import { NextResponse } from "next/server";
import { env, isApiBaseUrlConfigured } from "@/lib/env/client";

/**
 * Same-origin backend health proxy (Phase S).
 *
 * CORS finding: the FastAPI backend (backend/app/main.py) has no CORS
 * middleware configured at all -- confirmed by reading the source, not
 * assumed. Any direct browser fetch from the Next.js frontend's origin to
 * the Render backend's origin would be blocked by the browser's CORS
 * policy before this milestone even started, for every single endpoint,
 * regardless of which one is chosen as the health signal.
 *
 * Preferred-order resolution (per the M10.1 spec's own Phase S ordering):
 *   1. An existing endpoint with existing CORS behavior -- not available;
 *      there is no CORS behavior configured on any backend route today.
 *   2. A same-origin Next.js Route Handler proxy -- THIS FILE. The browser
 *      only ever talks to this Next.js server (same origin as the page
 *      itself); this handler's own `fetch()` to the Render backend runs
 *      server-to-server, where CORS does not apply at all (CORS is a
 *      browser-enforced mechanism). This fully avoids touching the
 *      backend, which is what Phase H/S explicitly prefer.
 *   3. A narrow backend CORS change -- NOT NEEDED, so not done. No backend
 *      file was touched for this milestone.
 *
 * Probe target: `GET {apiBaseUrl}/health`, the backend's public
 * process-liveness route. The incident routes now require an operator, so
 * they are no longer used as a probe. It proves the API process answered and
 * nothing about its database. The response body is never parsed or forwarded.
 *
 * Health states returned to the client: "live" | "unavailable" | "unknown"
 * only. "checking" is a client-side-only state (the query is in flight);
 * "waking" is never returned here -- there is no real backend/platform
 * signal available to distinguish "cold start" from "generically slow" or
 * "down," and inventing one would violate the Data Integrity Law.
 */

export const dynamic = "force-dynamic";

const HEALTH_PROBE_PATH = "/health";
const PROBE_TIMEOUT_MS = 4000;

export type BackendHealthStatus = "live" | "unavailable" | "unknown";

export async function GET() {
  const checkedAt = new Date().toISOString();

  if (!isApiBaseUrlConfigured()) {
    return NextResponse.json<{ status: BackendHealthStatus; checkedAt: string }>({
      status: "unknown",
      checkedAt,
    });
  }

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), PROBE_TIMEOUT_MS);

  try {
    // Any completed HTTP response proves the API process is reachable; the
    // status code is intentionally not inspected further.
    await fetch(`${env.apiBaseUrl}${HEALTH_PROBE_PATH}`, {
      method: "GET",
      signal: controller.signal,
      cache: "no-store",
    });
    return NextResponse.json<{ status: BackendHealthStatus; checkedAt: string }>({
      status: "live",
      checkedAt,
    });
  } catch {
    return NextResponse.json<{ status: BackendHealthStatus; checkedAt: string }>({
      status: "unavailable",
      checkedAt,
    });
  } finally {
    clearTimeout(timeout);
  }
}
