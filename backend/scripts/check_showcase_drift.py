"""Fails if rebuilding the showcase package changed any content.

`build_metadata.json` records when the build ran, and `manifest.json` records
that file's hash, so both always differ. Everything else, including every other
manifest entry, must match what is committed.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
VOLATILE = "build_metadata.json"


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout


def _without_volatile(manifest: dict) -> dict:
    files = [entry for entry in manifest["package_files"] if entry["path"] != VOLATILE]
    return {**manifest, "package_files": files}


def main() -> int:
    changed = [
        line for line in _git("status", "--porcelain", "--untracked-files=all", "--", "showcase/").splitlines()
        if line[3:] not in (f"showcase/{VOLATILE}", "showcase/manifest.json")
    ]
    committed = json.loads(_git("show", "HEAD:showcase/manifest.json"))
    rebuilt = json.loads((REPO_ROOT / "showcase" / "manifest.json").read_text(encoding="utf-8"))
    if _without_volatile(committed) != _without_volatile(rebuilt):
        changed.append("showcase/manifest.json (entries other than build_metadata.json)")
    for line in changed:
        print(f"drift: {line}")
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main())
