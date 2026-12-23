import { readFileSync, readdirSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";
import { SOURCE, TARGET, buildIndex, indexText } from "../../scripts/sync-experiments.mjs";

const files = (root: string): string[] =>
  readdirSync(root, { recursive: true, withFileTypes: true })
    .filter((entry) => entry.isFile())
    .map((entry) => relative(root, join(entry.parentPath, entry.name)))
    .sort();

describe("published experiments", () => {
  it("are an exact copy of experiments/ (run `pnpm sync:experiments`)", () => {
    expect(files(TARGET)).toEqual([...files(SOURCE), "index.json"].sort());
    for (const file of files(SOURCE)) {
      expect(readFileSync(join(TARGET, file), "utf-8"), file).toBe(readFileSync(join(SOURCE, file), "utf-8"));
    }
    expect(readFileSync(join(TARGET, "index.json"), "utf-8")).toBe(indexText(buildIndex()));
  });

  it("cite only evidence the run recorded", () => {
    for (const experiment of buildIndex()) {
      for (const diagnosis of experiment.diagnoses) {
        const folder = join(SOURCE, experiment.id, "diagnoses", diagnosis.id);
        const read = (name: string) => JSON.parse(readFileSync(join(folder, name), "utf-8"));
        const evidence = read("evidence.json");
        const known = new Set([...evidence.tool_evidence, ...evidence.retrieved].map((e) => e.evidence_id));
        for (const claim of read("audit.json").claims) {
          for (const cited of claim.evidence) {
            // An invented reference must never count as support.
            if (!known.has(cited.evidence_id)) expect(claim.verdict).not.toBe("supported");
          }
        }
      }
    }
  });
});
