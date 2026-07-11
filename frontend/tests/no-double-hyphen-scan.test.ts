import { describe, expect, it } from "vitest";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";

/**
 * M10.6 correction pass: the project owner requires that newly written
 * text never use a repeated hyphen character (two or more hyphen-minus
 * characters in a row). This scans every file that is wholly owned by
 * M10.6 (added outright, or replaced in full) and fails with the exact
 * file and line number of any violation.
 *
 * Scope is deliberately limited to whole-file-owned M10.6 content, not a
 * blanket repo scan. Several M10.6 changes are surgical edits inside
 * pre-existing files (e.g. `evidence-graph-detail.tsx`, `top-
 * navigation.tsx`, `foundation-page.test.tsx`) that also carry unrelated
 * historical prose using a repeated hyphen as an em dash; a whole-file
 * scan of those would force rewriting content this correction pass was
 * explicitly told not to touch (the instructions say not to rewrite
 * unrelated historical material merely because old content elsewhere
 * contains the same punctuation). Those files were manually audited and
 * every M10.6-added line fixed instead; this scan covers the files where
 * that ambiguity cannot arise because the entire file is M10.6's own
 * text.
 *
 * Never scans generated dependencies, lock files, third-party code,
 * historical frozen artifacts (e.g. `showcase/`), or legacy documentation
 * predating this milestone.
 *
 * Note: this file itself must be free of the forbidden sequence, so the
 * pattern below is built from a single-hyphen constant rather than typed
 * literally, and every message below describes the sequence in words
 * instead of quoting it.
 */

const FRONTEND_ROOT = process.cwd();

const WHOLLY_M10_6_OWNED_FILES = [
  "app/architecture/page.tsx",
  "app/engineering/page.tsx",
  "lib/architecture/system-map.ts",
  "lib/engineering/journey.ts",
  "components/architecture/system-map-explorer.tsx",
  "components/engineering/journey-explorer.tsx",
  "playwright.config.ts",
  "tests/evidence-graph-policy-block-color.test.tsx",
  "tests/evidence-graph-invalid-claim.test.tsx",
  "tests/showcase-artifact-integrity.test.ts",
  "tests/no-double-hyphen-scan.test.ts",
];

const HYPHEN = String.fromCharCode(45);
const REPEATED_HYPHEN_PATTERN = new RegExp(HYPHEN + HYPHEN + "+");

function listFilesRecursive(dir: string): string[] {
  const results: string[] = [];
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) {
      results.push(...listFilesRecursive(full));
    } else if (full.endsWith(".ts") || full.endsWith(".tsx")) {
      results.push(full);
    }
  }
  return results;
}

function findViolations(relPath: string): string[] {
  const absPath = join(FRONTEND_ROOT, relPath);
  const lines = readFileSync(absPath, "utf-8").split("\n");
  const violations: string[] = [];
  lines.forEach((line, index) => {
    if (REPEATED_HYPHEN_PATTERN.test(line)) {
      violations.push(`${relPath}:${index + 1}: ${line.trim()}`);
    }
  });
  return violations;
}

describe("M10.6 text compliance: no repeated hyphen characters", () => {
  it("no whole-file-owned M10.6 source or copy file contains a repeated hyphen", () => {
    const allViolations = WHOLLY_M10_6_OWNED_FILES.flatMap((relPath) => findViolations(relPath));
    expect(allViolations, `Found prohibited repeated-hyphen occurrences:\n${allViolations.join("\n")}`).toEqual([]);
  });

  it("no file under frontend/e2e/ contains a repeated hyphen (the entire directory is M10.6-owned)", () => {
    const e2eDir = join(FRONTEND_ROOT, "e2e");
    const files = listFilesRecursive(e2eDir).map((absPath) => absPath.slice(FRONTEND_ROOT.length + 1).split("\\").join("/"));
    const allViolations = files.flatMap((relPath) => findViolations(relPath));
    expect(allViolations, `Found prohibited repeated-hyphen occurrences:\n${allViolations.join("\n")}`).toEqual([]);
  });

  it("the WHOLLY_M10_6_OWNED_FILES list itself is not empty (a silently-broken scan is worse than no scan)", () => {
    expect(WHOLLY_M10_6_OWNED_FILES.length).toBeGreaterThan(5);
  });
});
