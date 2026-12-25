import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { vi } from "vitest";
import { SOURCE, buildIndex, indexText } from "../../scripts/sync-experiments.mjs";

/** Every experiment and run in the record, not only the ones the site features. */
const everything = () =>
  Object.fromEntries(
    readdirSync(SOURCE, { withFileTypes: true })
      .filter((entry) => entry.isDirectory())
      .map((entry) => {
        const runs = join(SOURCE, entry.name, "diagnoses");
        return [entry.name, existsSync(runs) ? readdirSync(runs) : []];
      }),
  );

/** Serves the recorded files to components, and records what was asked. */
export function serveExperiments() {
  const requested: string[] = [];
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const path = String(input);
    requested.push(path);
    try {
      const file = path.replace(/^\/experiments\//, "");
      if (file === "index.json") return new Response(indexText(buildIndex(SOURCE, everything())));
      return new Response(readFileSync(join(SOURCE, file), "utf-8"));
    } catch {
      return new Response("not found", { status: 404 });
    }
  });
  return requested;
}
