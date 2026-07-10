/**
 * Environment contract (Phase R). `NEXT_PUBLIC_ARGUS_API_BASE_URL` is the
 * one frontend-facing backend setting -- public because a future milestone
 * (M10.2+, LiveSSEAdapter) opens an EventSource directly from the browser
 * to `GET {apiBaseUrl}/incidents/{id}/events`, so it must already be
 * available client-side. It is ALSO read server-side, by
 * app/api/health/route.ts's same-origin health-check proxy (Phase S) --
 * one variable, two call sites, no duplication.
 *
 * No API keys or other secrets are read here or anywhere in this frontend
 * -- ARGUS's provider keys (Groq/OpenAI/Mongo/Redis) stay backend-only.
 */

const DEFAULT_LOCAL_API_BASE_URL = "http://localhost:8000";

function readApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_ARGUS_API_BASE_URL?.trim();
  if (configured) {
    return configured.replace(/\/+$/, "");
  }
  if (process.env.NODE_ENV !== "production") {
    return DEFAULT_LOCAL_API_BASE_URL;
  }
  return "";
}

export const env = {
  apiBaseUrl: readApiBaseUrl(),
} as const;

export function isApiBaseUrlConfigured(): boolean {
  return env.apiBaseUrl.length > 0;
}
