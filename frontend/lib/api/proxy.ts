/**
 * M10.2: shared server-side proxy helper for every Next.js Route Handler
 * under `app/api/argus/*`. Extends the exact CORS-avoidance pattern M10.1
 * already established for `app/api/health/route.ts`: the backend
 * (`backend/app/main.py`) has no CORS middleware, so any direct
 * cross-origin browser call (to a Render backend from a Vercel frontend
 * origin, or even across localhost ports in dev) would be blocked by the
 * browser before this milestone's real investigation submission/listing/
 * approval/event-stream calls could ever work.
 *
 * M10.1 resolved this for ONE read-only endpoint (health) with a
 * same-origin Route Handler proxy instead of a backend CORS change,
 * explicitly preferring that option. M10.2 needs several more real
 * backend calls (list/get incidents, submit an alert, approve, stream
 * events) -- rather than introduce a broad `CORSMiddleware` on the
 * backend (a wider blast radius, touching every route for every origin),
 * this extends the SAME narrow, already-accepted pattern: a thin
 * server-to-server proxy per endpoint, where CORS does not apply at all
 * (CORS is a browser-enforced mechanism; this code runs on the Next.js
 * server). Zero backend files are touched by this milestone.
 */

import { NextResponse } from "next/server";
import { env, isApiBaseUrlConfigured } from "@/lib/env/client";

export const BACKEND_UNCONFIGURED_STATUS = 503;

export function backendUnconfiguredResponse() {
  return NextResponse.json({ detail: "Backend API base URL is not configured." }, { status: BACKEND_UNCONFIGURED_STATUS });
}

/** JSON request/response proxy -- forwards method/body/query, relays the
 * backend's real status code and body verbatim. Never invents a success
 * response; a backend error (404/409/422/503/...) passes straight through. */
export async function proxyJson(
  path: string,
  init: { method: string; body?: unknown; searchParams?: URLSearchParams; authorization?: string | null },
): Promise<Response> {
  if (!isApiBaseUrlConfigured()) {
    return backendUnconfiguredResponse();
  }

  const url = new URL(`${env.apiBaseUrl}${path}`);
  if (init.searchParams) {
    for (const [key, value] of init.searchParams.entries()) {
      url.searchParams.set(key, value);
    }
  }

  try {
    const response = await fetch(url, {
      method: init.method,
      // Only the caller's own credential is forwarded. The server holds no
      // operator token, or every visitor would be an operator.
      headers: {
        ...(init.body !== undefined ? { "content-type": "application/json" } : {}),
        ...(init.authorization ? { authorization: init.authorization } : {}),
      },
      body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
      cache: "no-store",
    });
    const text = await response.text();
    return new Response(text, {
      status: response.status,
      headers: { "content-type": response.headers.get("content-type") ?? "application/json" },
    });
  } catch {
    return NextResponse.json({ detail: "Backend is unreachable." }, { status: 502 });
  }
}

/** Streaming (SSE) proxy -- forwards the upstream `text/event-stream` body
 * through unmodified, byte for byte, including the `Last-Event-ID` request
 * header and `?after_sequence=` query param the resume contract depends
 * on. Never synthesizes or buffers events; this is a transport pass-
 * through, not a second event source. */
export async function proxySse(path: string, request: Request): Promise<Response> {
  if (!isApiBaseUrlConfigured()) {
    return backendUnconfiguredResponse();
  }

  const requestUrl = new URL(request.url);
  const url = new URL(`${env.apiBaseUrl}${path}`);
  const afterSequence = requestUrl.searchParams.get("after_sequence");
  if (afterSequence !== null) {
    url.searchParams.set("after_sequence", afterSequence);
  }

  const lastEventId = request.headers.get("last-event-id");
  const authorization = request.headers.get("authorization");
  const headers: Record<string, string> = authorization ? { authorization } : {};
  if (lastEventId) {
    headers["last-event-id"] = lastEventId;
  }

  let upstream: Response;
  try {
    upstream = await fetch(url, { method: "GET", headers, cache: "no-store" });
  } catch {
    return NextResponse.json({ detail: "Backend is unreachable." }, { status: 502 });
  }

  if (!upstream.body) {
    return new Response(null, { status: upstream.status });
  }

  return new Response(upstream.body, {
    status: upstream.status,
    headers: {
      "content-type": upstream.headers.get("content-type") ?? "text/event-stream",
      "cache-control": "no-cache",
      connection: "keep-alive",
      "x-accel-buffering": "no",
    },
  });
}
