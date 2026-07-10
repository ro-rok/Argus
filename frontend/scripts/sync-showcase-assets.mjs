#!/usr/bin/env node
/**
 * M10.2: copies the frozen, hash-verified `ARGUS_SHOWCASE_PACKAGE_V1` demo
 * assets (`showcase/manifest.json`, and each incident's summary/replay/
 * evidence JSON files) from the repo root into `frontend/public/showcase/` so
 * the Investigation Theater's showcase-replay adapter can fetch them
 * same-origin, client-side, with zero backend calls -- exactly the "bundle
 * them as static frontend assets" architecture the original M9 roadmap
 * prompt specified.
 *
 * This is a byte-for-byte copy, never a transform: `showcase/` is generated
 * and hash-anchored by `backend/scripts/build_showcase_package.py` and is
 * not re-derived here. Re-run this script after any future showcase
 * package regeneration to keep `frontend/public/showcase/` in sync -- it is
 * not run automatically by `next build`, so drift is possible but always
 * detectable (`validate_showcase_package.py`'s hashes will no longer match
 * a stale copy).
 */
import { existsSync, mkdirSync, copyFileSync, readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = join(__dirname, "..", "..");
const SOURCE_DIR = join(REPO_ROOT, "showcase");
const TARGET_DIR = join(__dirname, "..", "public", "showcase");

const INCIDENT_FILES = ["summary.json", "replay.json", "evidence.json"];

function main() {
  if (!existsSync(SOURCE_DIR)) {
    console.error(`No showcase/ directory found at ${SOURCE_DIR} -- nothing to sync.`);
    process.exit(1);
  }

  mkdirSync(TARGET_DIR, { recursive: true });
  copyFileSync(join(SOURCE_DIR, "manifest.json"), join(TARGET_DIR, "manifest.json"));

  const manifest = JSON.parse(readFileSync(join(SOURCE_DIR, "manifest.json"), "utf-8"));
  const incidentIds = manifest.incident_ids ?? readdirSync(join(SOURCE_DIR, "incidents"));

  for (const incidentId of incidentIds) {
    const sourceIncidentDir = join(SOURCE_DIR, "incidents", incidentId);
    const targetIncidentDir = join(TARGET_DIR, "incidents", incidentId);
    mkdirSync(targetIncidentDir, { recursive: true });
    for (const file of INCIDENT_FILES) {
      copyFileSync(join(sourceIncidentDir, file), join(targetIncidentDir, file));
    }
  }

  console.log(`Synced ${incidentIds.length} showcase incident(s) into ${TARGET_DIR}`);
}

main();
