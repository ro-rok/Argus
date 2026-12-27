import { readFileSync, readdirSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";
import {
  FEATURED, SCORES_SOURCE, SCORES_TARGET, SOURCE, TARGET, buildIndex, indexText, publishedFiles,
} from "../../scripts/sync-experiments.mjs";
import { buildFailures, failuresText, loadRuns } from "../../scripts/collect-failures.mjs";

const files = (root: string): string[] =>
  readdirSync(root, { recursive: true, withFileTypes: true })
    .filter((entry) => entry.isFile())
    .map((entry) => relative(root, join(entry.parentPath, entry.name)))
    .sort();

describe("published experiments", () => {
  it("match the selection in experiments/ (run `pnpm sync:experiments`)", () => {
    const expected = publishedFiles();
    expect(files(TARGET)).toEqual([...expected.keys(), "index.json"].sort());
    for (const [file, text] of expected) {
      expect(readFileSync(join(TARGET, file), "utf-8"), file).toBe(text);
    }
    expect(readFileSync(join(TARGET, "index.json"), "utf-8")).toBe(indexText(buildIndex()));
  });

  it("carry no prompt text", () => {
    for (const file of files(TARGET)) {
      expect(file).not.toContain("judge_request");
      expect(readFileSync(join(TARGET, file), "utf-8"), file).not.toMatch(/You are |"prompt|investigation_guidance/);
    }
  });

  it("feature only runs that named the right component, unaltered", () => {
    const experiments = buildIndex();
    expect(experiments.map((e) => e.id).sort()).toEqual(Object.keys(FEATURED).sort());
    for (const experiment of experiments) {
      expect(experiment.diagnoses.map((d) => d.id).sort()).toEqual([...FEATURED[experiment.id]].sort());
      for (const diagnosis of experiment.diagnoses) {
        expect(diagnosis.rootCauseOutcome, `${experiment.id}/${diagnosis.id}`).toBe("correct");
        const audit = `${experiment.id}/diagnoses/${diagnosis.id}/audit.json`;
        expect(readFileSync(join(TARGET, audit), "utf-8")).toBe(readFileSync(join(SOURCE, audit), "utf-8"));
      }
    }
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

describe("published held-out scores", () => {
  it("are the scores the runner wrote (run `pnpm sync:experiments`)", () => {
    expect(readFileSync(SCORES_TARGET, "utf-8")).toBe(readFileSync(SCORES_SOURCE, "utf-8"));
  });
});

describe("published failed investigations", () => {
  const path = join(TARGET, "..", "evaluations", "failures.json");

  it("are selected from the stored runs (run `pnpm sync:experiments`)", () => {
    expect(readFileSync(path, "utf-8")).toBe(failuresText());
  });

  it("show the first match of every category, and carry no prompt text", () => {
    const runs = loadRuns();
    const { categories, searched } = buildFailures(runs);
    expect(searched.gated + searched.earlier).toBe(runs.length);
    for (const category of categories) {
      for (const { matched, example } of Object.values(category.eras)) {
        expect(example === null).toBe(matched === 0);
      }
    }
    expect(readFileSync(path, "utf-8")).not.toMatch(/You are |prompt_trace/);
  });
});
