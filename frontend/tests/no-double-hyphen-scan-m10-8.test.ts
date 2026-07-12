import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";

/**
 * M10.8 correction pass: the project owner requires that newly written text
 * never use a repeated hyphen character (two or more hyphen minus characters
 * in a row). This scans every file that is wholly owned by M10.8 (added
 * outright, or an existing file whose entire content was replaced) and fails
 * with the exact file and line number of any violation.
 *
 * Scope is deliberately limited to whole file owned M10.8 content, mirroring
 * `no-double-hyphen-scan.test.ts`'s M10.6 scope and
 * `no-double-hyphen-scan-m10-7.test.ts`'s M10.7 scope: files this milestone
 * only surgically edited (e.g. `components/theater/completion-panel.tsx`,
 * `components/theater/approval-panel.tsx`, `lib/hooks/use-investigation-
 * event-stream.ts`, `backend/app/services/investigation.py`) were manually
 * audited line by line for the text actually added, rather than swept
 * wholesale, since those files also carry unrelated historical prose this
 * correction pass was not asked to rewrite.
 *
 * Note: this file itself must be free of the forbidden sequence, so the
 * pattern below is built from a single hyphen constant rather than typed
 * literally, and every message below describes the sequence in words
 * instead of quoting it.
 */

const FRONTEND_ROOT = process.cwd();

const WHOLLY_M10_8_OWNED_FILES = [
  "lib/incidents/related-replay.ts",
  "components/theater/start-investigation-form.tsx",
  "tests/completion-panel.test.tsx",
  "tests/related-replay.test.ts",
  "tests/start-investigation-form.test.tsx",
  "e2e/utils/live-investigation-mocks.ts",
  "e2e/investigate.spec.ts",
  "e2e/live-investigation.spec.ts",
  "tests/no-double-hyphen-scan-m10-8.test.ts",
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

describe("M10.8 text compliance: no repeated hyphen characters", () => {
  it("no whole-file-owned M10.8 source, test, or spec file contains a repeated hyphen", () => {
    const allViolations = WHOLLY_M10_8_OWNED_FILES.flatMap((relPath) => findViolations(relPath));
    expect(allViolations, `Found prohibited repeated-hyphen occurrences:\n${allViolations.join("\n")}`).toEqual([]);
  });

  it("the WHOLLY_M10_8_OWNED_FILES list itself is not empty (a silently-broken scan is worse than no scan)", () => {
    expect(WHOLLY_M10_8_OWNED_FILES.length).toBeGreaterThan(5);
  });
});
