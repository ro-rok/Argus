"""M9.6: forbidden-file diff audit for the multi-scenario real-chaos
expansion milestone.

Re-hashes every path in `backend/evaluations/manifests/m9_6_pre_change_freeze_v1.json`'s
`immutable_m9_sources` section (exactly M9's own `SOURCE_PATHS` -- REAL-INC-
001/002/003 artifacts, the frozen M7 baseline/comparison, and every protected
production contract/provider module M9 already enforced) and fails if any of
them changed. Deliberately does NOT check `m9_6_pre_change_baseline` -- those
paths (chaos-002/003.yaml, rules.py, guard.py, etc.) are exactly what this
milestone is scoped to change; see `freeze_m9_6_sources.py`'s docstring.

Run with:
    python backend/scripts/audit_m9_6_immutable_paths.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from freeze_showcase_sources import REPO_ROOT, sha256_of_normalized  # noqa: E402

FREEZE_PATH = REPO_ROOT / "backend" / "evaluations" / "manifests" / "m9_6_pre_change_freeze_v1.json"


def main() -> int:
    if not FREEZE_PATH.is_file():
        print(f"FAIL: M9.6 pre-change freeze manifest not found at {FREEZE_PATH}. Run freeze_m9_6_sources.py first.")
        return 1

    frozen = json.loads(FREEZE_PATH.read_text(encoding="utf-8"))
    immutable_sources = frozen.get("immutable_m9_sources", {})

    changed: list[str] = []
    missing: list[str] = []

    for key, entry in sorted(immutable_sources.items()):
        abs_path = REPO_ROOT / entry["path"]
        if not abs_path.is_file():
            missing.append(entry["path"])
            continue
        current_hash = sha256_of_normalized(abs_path)
        if current_hash != entry["sha256"]:
            changed.append(f"{key} ({entry['path']}): frozen={entry['sha256'][:12]} current={current_hash[:12]}")

    ok = not changed and not missing

    if missing:
        print("FAIL: previously-frozen M9 source files are now missing from disk:")
        for rel_path in missing:
            print(f"  - {rel_path}")
    if changed:
        print("FAIL: M9-protected/immutable source files changed since the M9.6 pre-change freeze:")
        for entry in changed:
            print(f"  - {entry}")

    if ok:
        print(f"PASS: all {len(immutable_sources)} M9-protected/immutable source files remain byte-identical throughout M9.6.")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
