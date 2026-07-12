"""M9.7 Phase (protected historical artifacts): pre-implementation freeze
for the Semantic Grounding V3 milestone.

Extends M9's own `SOURCE_PATHS` (REAL-INC-001/002/003 artifacts, frozen M7
baseline/comparison, protected production contract/provider modules) with
everything M9.6 additively produced that M9.7 must also never mutate:
REAL-INC-004/005 run artifacts and forensics, their causal-contract
comparisons, the M9.6 model-shadow comparison artifacts, and the full
showcase incident/comparison package (replay transcripts, the multi-scenario
comparison). Also adds `causal_grounding.py`/`evidence_identity.py`
themselves to the protected set -- M9.7 builds ARGUS_CAUSAL_GROUNDING_V3
strictly ADDITIVELY on top of the existing ARGUS_CAUSAL_GROUNDING_V2
structural contract; that contract's own implementation must not change one
byte during this milestone.

Run with:
    python backend/scripts/freeze_m9_7_sources.py

Enforced by `backend/scripts/audit_m9_7_immutable_paths.py`, which re-hashes
every path recorded here and fails on any drift.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from freeze_showcase_sources import REPO_ROOT, SOURCE_PATHS, sha256_of_normalized  # noqa: E402

FREEZE_CONTRACT_VERSION = "ARGUS_M9_7_PRE_CHANGE_FREEZE_V1"
OUTPUT_PATH = REPO_ROOT / "backend" / "evaluations" / "manifests" / "m9_7_pre_change_freeze_v1.json"

# Everything M9.6 additively produced (real incidents 004/005, their
# forensics/comparisons, the shadow model-validation study, and the full
# showcase package) plus the V2 structural grounding contract's own
# implementation modules -- all of it must remain byte-identical throughout
# M9.7. ARGUS_CAUSAL_GROUNDING_V3 is built as new, separate modules
# (app/agent/investigation/{semantic_grounding,semantic_judge}.py), never as
# edits to any path listed here.
M9_7_ADDITIONAL_IMMUTABLE_PATHS: dict[str, str] = {
    # REAL-INC-004 (M9.6, chaos-002)
    "REAL-INC-004.run": "backend/chaos/artifacts/real-incidents/REAL-INC-004/run-20260709T112408Z-3cb339e7/run.json",
    "REAL-INC-004.forensic_report": "backend/evaluations/chaos/forensics/REAL-INC-004/report.md",
    "REAL-INC-004.forensic_findings": "backend/evaluations/chaos/forensics/REAL-INC-004/findings.json",
    "REAL-INC-004.forensic_evidence_trace": "backend/evaluations/chaos/forensics/REAL-INC-004/evidence_trace.json",
    "REAL-INC-004.causal_contract_comparison": "backend/evaluations/chaos/causal_contract_comparisons/m9-6-real-inc-004-comparison-1/comparison.json",
    "REAL-INC-004.causal_contract_comparison_report": "backend/evaluations/chaos/causal_contract_comparisons/m9-6-real-inc-004-comparison-1/report.md",
    # REAL-INC-005 (M9.6, chaos-003) -- the milestone's own falsification target
    "REAL-INC-005.run": "backend/chaos/artifacts/real-incidents/REAL-INC-005/run-20260709T113208Z-c260e439/run.json",
    "REAL-INC-005.forensic_report": "backend/evaluations/chaos/forensics/REAL-INC-005/report.md",
    "REAL-INC-005.forensic_findings": "backend/evaluations/chaos/forensics/REAL-INC-005/findings.json",
    "REAL-INC-005.forensic_evidence_trace": "backend/evaluations/chaos/forensics/REAL-INC-005/evidence_trace.json",
    "REAL-INC-005.causal_contract_comparison": "backend/evaluations/chaos/causal_contract_comparisons/m9-6-real-inc-005-comparison-1/comparison.json",
    "REAL-INC-005.causal_contract_comparison_report": "backend/evaluations/chaos/causal_contract_comparisons/m9-6-real-inc-005-comparison-1/report.md",
    # M9.6 pre-change freeze itself (proves M9.7 starts from what M9.6 ended on)
    "M9_6.pre_change_freeze": "backend/evaluations/manifests/m9_6_pre_change_freeze_v1.json",
    # M9.6 same-evidence model-shadow comparison artifacts (the backend-owned
    # source; the showcase/ copy is a derived showcase-package file and is
    # deliberately NOT protected here; see the note below.
    "model_validation.m9_6_shadow_results": "backend/evaluations/model_validation/m9_6_shadow_results.json",
    "model_validation.m9_6_shadow_summary": "backend/evaluations/model_validation/m9_6_shadow_summary.json",
    "model_validation.m9_6_shadow_comparison_by_incident": "backend/evaluations/model_validation/m9_6_shadow_comparison_by_incident.json",
    # NOTE (M10.10 HARDEN-001, Strategy C): every `showcase/**` file was
    # PREVIOUSLY listed here too (replay/evidence/forensic/summary per
    # incident, plus the comparison bundles and the showcase model-validation
    # copies). That was a mixed protection contract: it tried to make the
    # derived showcase package immutable through the same historical-source
    # freeze meant for REAL-INC-00N run artifacts and production contract
    # modules. The showcase package is legitimately regenerated whenever a
    # new, accepted derived view is added (it was regenerated after this
    # freeze was taken, to fold in Semantic Grounding V3 data for REAL-INC-004/
    # 005: a real, intentional content change, confirmed against git history,
    # not drift). Its integrity is already correctly enforced by
    # `build_showcase_package.py` (reproducible builder) plus
    # `validate_showcase_package.py`/`showcase/manifest.json` (deterministic
    # hash inventory), so protecting it a second time here via a stale
    # pre-M9.7 snapshot only produces permanent false-positive drift.
    # `showcase/**` paths are retired from this manifest; they remain fully
    # covered by the showcase build/validate pair instead.
    # The V2 structural grounding contract itself -- ARGUS_CAUSAL_GROUNDING_V3
    # is additive; this implementation must not change one byte.
    "contract.causal_grounding": "backend/app/agent/investigation/causal_grounding.py",
    "contract.evidence_identity": "backend/app/agent/investigation/evidence_identity.py",
    "contract.chaos_rules": "backend/evaluations/chaos/rules.py",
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

    additional_sources, additional_missing = _hash_section(M9_7_ADDITIONAL_IMMUTABLE_PATHS)
    if additional_missing:
        raise FileNotFoundError(f"M9.7 additional protected path(s) missing: {additional_missing}")

    all_sources = {**m9_sources, **additional_sources}

    return {
        "contract_version": FREEZE_CONTRACT_VERSION,
        "derived_from": [
            "backend/evaluations/manifests/showcase_source_freeze_v1.json (M9, untouched)",
            "backend/evaluations/manifests/m9_6_pre_change_freeze_v1.json (M9.6, untouched)",
        ],
        "immutable_source_count": len(all_sources),
        "immutable_sources": all_sources,
    }


def main() -> None:
    freeze = build_freeze()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(freeze, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH.relative_to(REPO_ROOT)} ({freeze['immutable_source_count']} protected sources).")


if __name__ == "__main__":
    sys.exit(main())
