import type { Page } from "@playwright/test";

/**
 * M10.6 Phase F: fails a spec on any unexpected `console.error`,
 * `pageerror` (uncaught exception), or React hydration-mismatch warning.
 * Only explicitly documented, expected messages may be allowed through;
 * never a blanket suppression.
 *
 * Known expected noise, documented rather than silently ignored:
 *   - none currently. If a real one is found, add it here with a comment
 *     explaining why it is expected, not just to make a spec pass.
 */
const ALLOWED_MESSAGE_PATTERNS: RegExp[] = [];

export interface ConsoleGuard {
  errors: string[];
  assertClean(): void;
}

export function installConsoleGuard(page: Page): ConsoleGuard {
  const errors: string[] = [];

  page.on("console", (message) => {
    if (message.type() !== "error") return;
    const text = message.text();
    if (ALLOWED_MESSAGE_PATTERNS.some((pattern) => pattern.test(text))) return;
    errors.push(text);
  });

  page.on("pageerror", (error) => {
    errors.push(`pageerror: ${error.message}`);
  });

  return {
    errors,
    assertClean() {
      if (errors.length > 0) {
        throw new Error(`Unexpected browser console errors:\n${errors.join("\n")}`);
      }
    },
  };
}
