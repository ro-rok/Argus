"""M9 Phase 6: forbidden-file diff audit.

Re-hashes every path listed in `backend/scripts/freeze_showcase_sources.py`'s
`SOURCE_PATHS` and compares against the frozen manifest
(`backend/evaluations/manifests/showcase_source_freeze_v1.json`, itself
tracked in git). Exits non-zero and prints every path whose bytes changed if
any real-incident artifact, frozen M7 baseline artifact, M8 forensic report,
or protected production contract/provider module was modified since the
freeze was taken.

This is the mechanical enforcement of M9's global rule set ("No mutation of
REAL-INC-001/002/003", "No mutation of frozen M7 baseline artifacts", "No
mutation of M8 forensic reports", "No evaluator/scorer/schema/provider
changes") -- it does not trust prose claims of non-mutation, it re-derives
identity and diffs it.

Run with:
    python backend/scripts/audit_forbidden_file_changes.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from freeze_showcase_sources import REPO_ROOT, SOURCE_PATHS, sha256_of  # noqa: E402

FREEZE_PATH = REPO_ROOT / "backend" / "evaluations" / "manifests" / "showcase_source_freeze_v1.json"


def main() -> int:
    if not FREEZE_PATH.is_file():
        print(f"FAIL: frozen source manifest not found at {FREEZE_PATH}. Run freeze_showcase_sources.py first.")
        return 1

    frozen = json.loads(FREEZE_PATH.read_text(encoding="utf-8"))
    frozen_sources = frozen.get("sources", {})

    changed: list[str] = []
    missing: list[str] = []
    unfrozen: list[str] = []

    for key, rel_path in sorted(SOURCE_PATHS.items()):
        abs_path = REPO_ROOT / rel_path
        if key not in frozen_sources:
            unfrozen.append(key)
            continue
        if not abs_path.is_file():
            missing.append(rel_path)
            continue
        current_hash = sha256_of(abs_path)
        frozen_hash = frozen_sources[key]["sha256"]
        if current_hash != frozen_hash:
            changed.append(f"{key} ({rel_path}): frozen={frozen_hash[:12]} current={current_hash[:12]}")

    ok = not changed and not missing and not unfrozen

    if unfrozen:
        print("FAIL: source keys present in SOURCE_PATHS but absent from the frozen manifest (re-run freeze_showcase_sources.py):")
        for key in unfrozen:
            print(f"  - {key}")
    if missing:
        print("FAIL: previously-frozen source files are now missing from disk:")
        for rel_path in missing:
            print(f"  - {rel_path}")
    if changed:
        print("FAIL: protected/immutable source files changed since the freeze:")
        for entry in changed:
            print(f"  - {entry}")

    if ok:
        print(f"PASS: all {len(SOURCE_PATHS)} protected/immutable source files are byte-identical to the frozen manifest.")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
