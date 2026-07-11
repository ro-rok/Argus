import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";

/**
 * M10.7 correction pass: the project owner requires that newly written text
 * never use a repeated hyphen character (two or more hyphen minus characters
 * in a row). This scans every file that is wholly owned by M10.7 (added
 * outright, never a surgical edit inside older, unrelated prose) and fails
 * with the exact file and line number of any violation.
 *
 * Scope is deliberately limited to whole file owned M10.7 content, mirroring
 * `no-double-hyphen-scan.test.ts`'s M10.6 scope: files this milestone only
 * partially edited (e.g. `app/incidents/page.tsx`, `lib/homepage/fault-classes.ts`)
 * were manually audited for the lines actually added, rather than swept
 * wholesale, since those files also carry unrelated historical prose this
 * correction pass was not asked to rewrite.
 *
 * Note: this file itself must be free of the forbidden sequence, so the
 * pattern below is built from a single hyphen constant rather than typed
 * literally, and every message below describes the sequence in words
 * instead of quoting it.
 */

const FRONTEND_ROOT = process.cwd();

const WHOLLY_M10_7_OWNED_FILES = [
  "lib/incidents/corpus.ts",
  "lib/hooks/use-incidents-view.ts",
  "lib/hooks/use-incident-corpus.ts",
  "lib/hooks/use-reduced-motion-safe.ts",
  "components/incidents/incidents-corpus-shell.tsx",
  "components/incidents/all-incidents-view.tsx",
  "components/incidents/engineering-evolution-view.tsx",
  "components/incidents/fault-classes-view.tsx",
  "tests/incident-corpus.test.ts",
  "tests/incident-corpus-real-artifacts.test.ts",
  "tests/incidents-corpus-shell.test.tsx",
  "tests/no-double-hyphen-scan-m10-7.test.ts",
  "e2e/incidents-corpus.spec.ts",
];

const HYPHEN = String.fromCharCode(45);
const REPEATED_HYPHEN_PATTERN = new RegExp(HYPHEN + HYPHEN + "+");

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

describe("M10.7 text compliance: no repeated hyphen characters", () => {
  it("no whole-file-owned M10.7 source, test, or spec file contains a repeated hyphen", () => {
    const allViolations = WHOLLY_M10_7_OWNED_FILES.flatMap((relPath) => findViolations(relPath));
    expect(allViolations, `Found prohibited repeated-hyphen occurrences:\n${allViolations.join("\n")}`).toEqual([]);
  });

  it("the WHOLLY_M10_7_OWNED_FILES list itself is not empty (a silently-broken scan is worse than no scan)", () => {
    expect(WHOLLY_M10_7_OWNED_FILES.length).toBeGreaterThan(5);
  });
});
