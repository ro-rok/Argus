import { readFileSync } from "node:fs";
import { join } from "node:path";
import { vi } from "vitest";

/** Serves the real published files to components, and records what was asked. */
export function serveExperiments() {
  const requested: string[] = [];
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const path = String(input);
    requested.push(path);
    try {
      return new Response(readFileSync(join(process.cwd(), "public", path), "utf-8"));
    } catch {
      return new Response("not found", { status: 404 });
    }
  });
  return requested;
}
