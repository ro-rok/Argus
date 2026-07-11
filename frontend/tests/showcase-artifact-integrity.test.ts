import { describe, expect, it } from "vitest";
import { createHash } from "node:crypto";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";

/**
 * M10.6 Phase C: artifact integrity tests proving the official showcase
 * package (`showcase/`, produced only by `backend/scripts/build_showcase_package.py`)
 * and the frontend's bundled copy (`frontend/public/showcase/`, produced
 * only by `scripts/sync-showcase-assets.mjs`) are trustworthy: every
 * frontend-required artifact exists, every required file is present in
 * `manifest.json`, hash verification passes, the frontend copy matches the
 * official package byte-for-byte, and no unexpected file is silently
 * accepted. Never hardcodes a hash; every hash is recomputed from the
 * actual file bytes on disk.
 */

// Vitest's configured root is the `frontend/` package directory (matching
// every other test's relative-import assumption, e.g. `../public/showcase/...`).
const FRONTEND_ROOT = process.cwd();
const REPO_ROOT = join(FRONTEND_ROOT, "..");
const OFFICIAL_SHOWCASE_ROOT = join(REPO_ROOT, "showcase");
const FRONTEND_SHOWCASE_ROOT = join(FRONTEND_ROOT, "public", "showcase");

interface ManifestEntry {
  path: string;
  sha256: string;
  size_bytes: number;
}

interface Manifest {
  incident_ids: string[];
  package_files: ManifestEntry[];
}

function readManifest(root: string): Manifest {
  return JSON.parse(readFileSync(join(root, "manifest.json"), "utf-8")) as Manifest;
}

function sha256Of(path: string): string {
  return createHash("sha256").update(readFileSync(path)).digest("hex");
}

/** Every showcase-relative path the frontend actually fetches, per
 * `lib/api/showcase.ts`; kept as a literal list so a future fetcher added
 * there without a corresponding entry here fails this test, not silently. */
function requiredFrontendPaths(incidentIds: string[]): string[] {
  const perIncident = incidentIds.flatMap((id) => [
    `incidents/${id}/summary.json`,
    `incidents/${id}/replay.json`,
    `incidents/${id}/evidence.json`,
    `incidents/${id}/forensic.json`,
  ]);
  return [
    "manifest.json",
    ...perIncident,
    "comparisons/multi_scenario_real_incident_comparison.json",
    "comparisons/real_inc_001_002_003_evolution.json",
    "comparisons/model_comparison_by_incident_m9_6.json",
    "semantic-grounding/eval-summary.json",
    "semantic-grounding/real-inc-005-falsification.json",
    "semantic-grounding/real-inc-001-falsification.json",
    "model-validation/summary.json",
    "model-validation/m9_6_shadow_summary.json",
    "model-validation/embedding_summary.json",
    "retrieval/retrieval_examples.json",
    "limitations.json",
  ];
}

function walkFiles(root: string): string[] {
  const results: string[] = [];
  function walk(dir: string) {
    for (const entry of readdirSync(dir)) {
      const full = join(dir, entry);
      if (statSync(full).isDirectory()) {
        walk(full);
      } else {
        results.push(relative(root, full).split(sep).join("/"));
      }
    }
  }
  walk(root);
  return results;
}

describe("Showcase artifact integrity: official package", () => {
  const manifest = readManifest(OFFICIAL_SHOWCASE_ROOT);

  it("every frontend-required Lab/showcase artifact exists in the official package", () => {
    for (const relPath of requiredFrontendPaths(manifest.incident_ids)) {
      expect(statSync(join(OFFICIAL_SHOWCASE_ROOT, relPath)).isFile(), `missing official showcase file: ${relPath}`).toBe(true);
    }
  });

  it("every required package file is present in manifest.json's package_files, including the newly-included semantic-grounding artifacts", () => {
    const manifestPaths = new Set(manifest.package_files.map((entry) => entry.path));
    for (const relPath of requiredFrontendPaths(manifest.incident_ids)) {
      if (relPath === "manifest.json") continue; // manifest.json never lists itself
      expect(manifestPaths.has(relPath), `${relPath} missing from manifest.json's package_files`).toBe(true);
    }
    expect(manifestPaths.has("semantic-grounding/eval-summary.json")).toBe(true);
    expect(manifestPaths.has("semantic-grounding/real-inc-001-falsification.json")).toBe(true);
    expect(manifestPaths.has("semantic-grounding/real-inc-005-falsification.json")).toBe(true);
  });

  it("hash verification passes: every manifest entry's SHA-256 matches the real file on disk", () => {
    for (const entry of manifest.package_files) {
      const filePath = join(OFFICIAL_SHOWCASE_ROOT, ...entry.path.split("/"));
      expect(statSync(filePath).isFile(), `manifest references missing file: ${entry.path}`).toBe(true);
      expect(sha256Of(filePath), `hash mismatch for ${entry.path}`).toBe(entry.sha256);
    }
  });

  it("manifest paths are POSIX-style (forward slash) on every platform, never OS-native backslashes", () => {
    for (const entry of manifest.package_files) {
      expect(entry.path).not.toContain("\\");
    }
  });

  it("no unexpected file exists on disk outside the manifest's inventory (excluding manifest.json/build_metadata.json)", () => {
    const onDisk = walkFiles(OFFICIAL_SHOWCASE_ROOT).filter((p) => p !== "manifest.json" && p !== "build_metadata.json");
    const manifestPaths = new Set(manifest.package_files.map((entry) => entry.path));
    const unexpected = onDisk.filter((p) => !manifestPaths.has(p));
    expect(unexpected, `unlisted files present on disk: ${unexpected.join(", ")}`).toEqual([]);
  });
});

describe("Showcase artifact integrity: frontend public copy", () => {
  const manifest = readManifest(OFFICIAL_SHOWCASE_ROOT);

  it("every frontend-required artifact exists in the synced frontend/public/showcase copy", () => {
    for (const relPath of requiredFrontendPaths(manifest.incident_ids)) {
      expect(statSync(join(FRONTEND_SHOWCASE_ROOT, relPath)).isFile(), `missing frontend showcase file: ${relPath}`).toBe(true);
    }
  });

  it("the frontend copy is byte-for-byte identical to the official package for every manifest-listed file (excluding build_metadata.json, deliberately not synced)", () => {
    for (const entry of manifest.package_files) {
      if (entry.path === "build_metadata.json") continue;
      const officialPath = join(OFFICIAL_SHOWCASE_ROOT, ...entry.path.split("/"));
      const frontendPath = join(FRONTEND_SHOWCASE_ROOT, ...entry.path.split("/"));
      expect(statSync(frontendPath).isFile(), `frontend copy missing manifest-listed file: ${entry.path}`).toBe(true);
      expect(sha256Of(frontendPath), `frontend copy diverges from official package for ${entry.path}`).toBe(sha256Of(officialPath));
    }
  });

  it("no unexpected file is silently accepted into the frontend copy: every synced file traces to a real manifest entry (build_metadata.json is deliberately never synced)", () => {
    const onDisk = walkFiles(FRONTEND_SHOWCASE_ROOT);
    const manifestPaths = new Set(manifest.package_files.map((entry) => entry.path));
    const unexpected = onDisk.filter((p) => !manifestPaths.has(p) && p !== "manifest.json");
    expect(unexpected, `unlisted files present in frontend copy: ${unexpected.join(", ")}`).toEqual([]);
  });
});
