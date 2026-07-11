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
 * M10.3: also copies `showcase/comparisons/*.json` (multi-scenario fault-class
 * breadth, REAL-INC-001->002->003 engineering evolution) and
 * `showcase/semantic-grounding/*.json` (the frozen 19-case V2-vs-V3 eval
 * summary and the REAL-INC-001/005 falsification reports) so the homepage's
 * fault-class, engineering-evolution, headline-metric, and semantic-grounding
 * sections can read real accepted artifacts with zero backend calls. These
 * semantic-grounding files are themselves verbatim copies of
 * `backend/evaluations/semantic_grounding/runs/.../summary.json` and
 * `.../report.json` -- placed under `showcase/` so this one script remains
 * the single sync point into the frontend bundle.
 *
 * M10.5 (ARGUS Lab): also copies each incident's `forensic.json` (already
 * present under `showcase/incidents/{id}/` -- previously left unsynced
 * because no frontend surface consumed it yet), `showcase/model-validation/*.json`
 * (M9.3/M9.6 model + embedding validation shadow results) and
 * `showcase/retrieval/*.json` (the Phase B retrieval spot-check), plus the
 * top-level `limitations.json`, so the Lab's Models/Retrieval/Failure
 * Analysis tabs can read real accepted artifacts with zero backend calls.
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

const INCIDENT_FILES = ["summary.json", "replay.json", "evidence.json", "forensic.json"];
const OPTIONAL_SUBDIR_COPIES = ["comparisons", "semantic-grounding", "model-validation", "retrieval"];
const OPTIONAL_ROOT_FILES = ["limitations.json"];

function copyJsonFilesInDir(sourceDir, targetDir) {
  if (!existsSync(sourceDir)) return 0;
  mkdirSync(targetDir, { recursive: true });
  const files = readdirSync(sourceDir).filter((name) => name.endsWith(".json"));
  for (const file of files) {
    copyFileSync(join(sourceDir, file), join(targetDir, file));
  }
  return files.length;
}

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

  for (const subdir of OPTIONAL_SUBDIR_COPIES) {
    const count = copyJsonFilesInDir(join(SOURCE_DIR, subdir), join(TARGET_DIR, subdir));
    if (count > 0) console.log(`Synced ${count} file(s) from showcase/${subdir}/ into ${TARGET_DIR}/${subdir}/`);
  }

  for (const file of OPTIONAL_ROOT_FILES) {
    const sourceFile = join(SOURCE_DIR, file);
    if (!existsSync(sourceFile)) continue;
    copyFileSync(sourceFile, join(TARGET_DIR, file));
    console.log(`Synced showcase/${file} into ${TARGET_DIR}/${file}`);
  }
}

main();
