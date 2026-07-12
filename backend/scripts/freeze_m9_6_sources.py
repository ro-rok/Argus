"""M9.6 Phase A: additive pre-change freeze for the multi-scenario real-chaos
expansion + model-comparison-overlay milestone.

This deliberately does NOT overwrite `showcase_source_freeze_v1.json` (the
frozen M9 manifest) -- doing so would destroy the M9 acceptance record. This
script imports M9's own `SOURCE_PATHS` unchanged (so the exact same set of
REAL-INC-001/002/003 artifacts, M7 baseline/comparison, and protected
contract/provider modules stays the single source of truth for what must
never mutate) and additively records:

  1. Every M9 `SOURCE_PATHS` entry, re-hashed now -- proves M9.6 starts from
     the same byte-identical state M9 ended on.
  2. A new `m9_6_pre_change_baseline` section: the CURRENT (about-to-be-
     repaired) bytes of chaos-002.yaml/chaos-003.yaml, the M8.6 evaluator
     rules and M8.5 guard module (both of which declare chaos-002/003
     blocked), and the existing showcase manifest/limitations outputs. These
     are expected to change during M9.6 (that is the milestone) -- recording
     their pre-change hash here is provenance for the final report's diff,
     not an immutability gate.

`backend/scripts/audit_m9_6_immutable_paths.py` is the actual enforcement
gate: it only re-checks section (1) above (the real "must never change"
set), exactly mirroring `audit_forbidden_file_changes.py`'s logic but reading
from this milestone's own frozen manifest.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from freeze_showcase_sources import REPO_ROOT, SOURCE_PATHS, sha256_of_normalized  # noqa: E402

FREEZE_CONTRACT_VERSION = "ARGUS_M9_6_PRE_CHANGE_FREEZE_V1"
OUTPUT_PATH = REPO_ROOT / "backend" / "evaluations" / "manifests" / "m9_6_pre_change_freeze_v1.json"

# About-to-be-repaired or about-to-be-extended paths. Recording their
# pre-change bytes here is informational provenance, not an immutability
# gate -- these are exactly the files M9.6 is scoped to change.
M9_6_PRE_CHANGE_BASELINE_PATHS: dict[str, str] = {
    "chaos.scenario_002": "backend/chaos/scenarios/chaos-002.yaml",
    "chaos.scenario_003": "backend/chaos/scenarios/chaos-003.yaml",
    "chaos.scenario_001": "backend/chaos/scenarios/chaos-001.yaml",
    "chaos.real_incident_guard": "backend/chaos/real_incident/guard.py",
    "evaluations.chaos_rules": "backend/evaluations/chaos/rules.py",
    "chaos.schemas": "backend/chaos/schemas.py",
    "chaos.controller_runner": "backend/chaos/controller/runner.py",
    "testbed.docker_compose": "testbed/docker-compose.yml",
    "showcase.manifest": "showcase/manifest.json",
    "showcase.limitations": "showcase/limitations.json",
    "docs.limitations": "docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md",
}


def _hash_section(paths: dict[str, str]) -> tuple[dict[str, dict], list[str]]:
    section: dict[str, dict] = {}
    missing: list[str] = []
    for key, rel_path in sorted(paths.items()):
        abs_path = REPO_ROOT / rel_path
        if not abs_path.is_file():
            missing.append(rel_path)
            continue
        section[key] = {"path": rel_path, "sha256": sha256_of_normalized(abs_path), "size_bytes": abs_path.stat().st_size}
    return section, missing


def build_freeze() -> dict:
    m9_sources, m9_missing = _hash_section(SOURCE_PATHS)
    if m9_missing:
        raise FileNotFoundError(f"M9 frozen source(s) missing from disk (must not happen): {m9_missing}")

    baseline_sources, baseline_missing = _hash_section(M9_6_PRE_CHANGE_BASELINE_PATHS)
    if baseline_missing:
        raise FileNotFoundError(f"M9.6 pre-change baseline path(s) missing: {baseline_missing}")

    return {
        "contract_version": FREEZE_CONTRACT_VERSION,
        "derived_from": "backend/evaluations/manifests/showcase_source_freeze_v1.json (M9, untouched)",
        "immutable_m9_source_count": len(m9_sources),
        "immutable_m9_sources": m9_sources,
        "m9_6_pre_change_baseline_count": len(baseline_sources),
        "m9_6_pre_change_baseline": baseline_sources,
    }


def main() -> None:
    freeze = build_freeze()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(freeze, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"Wrote {OUTPUT_PATH.relative_to(REPO_ROOT)} "
        f"({freeze['immutable_m9_source_count']} immutable M9 sources, "
        f"{freeze['m9_6_pre_change_baseline_count']} M9.6 pre-change baseline paths)."
    )


if __name__ == "__main__":
    sys.exit(main())
